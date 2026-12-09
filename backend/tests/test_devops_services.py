import time
from types import SimpleNamespace
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.config import Settings, settings
from backend.app.database import Base
from backend.app.models import (
    ContainerModel,
    EventModel,
    MonitoringCheckModel,
    RecoveryEventModel,
    ServiceAlertModel,
)
from backend.app.services.ansible_manager import AnsibleManager
from backend.app.services.docker_manager import docker_manager
from backend.app.services.health_monitor import HealthCheckResult, health_monitor
from backend.app.services.nagios_manager import NagiosManager
from backend.app.services.nagios_recovery_manager import NagiosRecoveryManager


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'devops-tests.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine)
    session = test_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _status_record(state: int, last_check: int, output: str) -> str:
    return f"""info {{
    version=4.4.0
}}
programstatus {{
    pid=1
}}
servicestatus {{
    host_name=orchestrator-backend
    service_description=FastAPI API
    current_state={state}
    plugin_output={output}
    last_check={last_check}
}}
"""


def test_nagios_status_persists_checks_and_resolves_alerts(db_session, tmp_path):
    status_file = tmp_path / "status.dat"
    manager = NagiosManager(str(status_file))
    now = int(time.time())
    status_file.write_text(_status_record(2, now, "HTTP CRITICAL - connection refused"))

    snapshot = manager.collect(db_session)
    assert snapshot["available"] is True
    assert snapshot["services"][0]["status"] == "DOWN"
    assert snapshot["alerts"][0].active is True
    assert db_session.query(MonitoringCheckModel).count() == 1

    status_file.write_text(_status_record(0, now + 1, "HTTP OK - 200"))
    snapshot = manager.collect(db_session)

    alert = db_session.query(ServiceAlertModel).one()
    assert snapshot["services"][0]["status"] == "UP"
    assert alert.active is False
    assert alert.resolved_at is not None
    assert db_session.query(MonitoringCheckModel).count() == 2


def test_nagios_missing_status_file_is_explicitly_unavailable(tmp_path):
    available, detail, services = NagiosManager(
        str(tmp_path / "missing-status.dat")
    ).read_services()

    assert available is False
    assert "unavailable" in detail
    assert services == []

def test_nagios_malformed_status_file_is_unavailable(tmp_path):
    status_file = tmp_path / "status.dat"
    status_file.write_text("servicestatus {\n    current_state=2\n")

    available, detail, services = NagiosManager(str(status_file)).read_services()

    assert available is False
    assert "malformed" in detail
    assert services == []

def test_empty_environment_values_use_settings_defaults(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")

    configured = Settings(_env_file=None)

    assert configured.DATABASE_URL == "sqlite:///./orchestrator.db"


def test_nagios_recovery_only_restarts_mapped_container_and_respects_cooldown(
    db_session, monkeypatch
):
    service_key = "orchestrator-backend/FastAPI API"
    container = ContainerModel(
        name="api-container",
        image="example/api:latest",
        docker_id="docker-api-id",
        desired_state="running",
        actual_status="exited",
        health_status="unhealthy",
        auto_restart=True,
    )
    db_session.add(container)
    db_session.commit()

    restart_calls = []
    monkeypatch.setattr(settings, "NAGIOS_RECOVERY_MAP", {service_key: "api-container"})
    monkeypatch.setattr(
        docker_manager, "restart", lambda docker_id: restart_calls.append(docker_id)
    )
    monkeypatch.setattr(
        health_monitor,
        "check_container_health",
        lambda target: HealthCheckResult(True, "running", "healthy", "HTTP probe succeeded"),
    )

    manager = NagiosRecoveryManager()
    down_service = [{
        "service_key": service_key,
        "status": "DOWN",
        "response": "connection refused",
    }]
    manager.recover_down_services(db_session, down_service)
    manager.recover_down_services(db_session, down_service)

    event = db_session.query(RecoveryEventModel).one()
    assert restart_calls == ["docker-api-id"]
    assert event.status == "succeeded"
    assert db_session.query(EventModel).filter(
        EventModel.event_type == "NAGIOS_RECOVERY"
    ).count() == 1
    assert container.restart_count == 1


def test_ansible_execution_uses_only_fixed_runner_arguments(monkeypatch):
    calls = []

    class FakeRunner:
        status = "running"

        def reload(self):
            return None

        def exec_run(self, command, **kwargs):
            calls.append((command, kwargs))
            return SimpleNamespace(exit_code=0, output=b"playbook ok")

    class FakeContainers:
        def get(self, name):
            assert name == settings.ANSIBLE_RUNNER_CONTAINER
            return FakeRunner()

    class FakeClient:
        containers = FakeContainers()

    monkeypatch.setattr(docker_manager, "get_client", lambda: FakeClient())
    exit_code, output = AnsibleManager._run_playbook("restart")

    assert exit_code == 0
    assert output == "playbook ok"
    assert calls[0][0][-2:] == ["--tags", "restart"]
    assert calls[0][1]["workdir"] == "/workspace"
