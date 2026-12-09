import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.main import app
from backend.app.database import Base, get_db
from backend.app.models import DeploymentModel
from backend.app.services.ansible_manager import ansible_manager
from backend.app.services.nagios_manager import nagios_manager

TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

def test_api_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "docker_connected" in data
    assert "containers_managed" in data

def test_api_system_stats():
    response = client.get("/api/system/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_containers" in data
    assert "running_containers" in data
    assert "healthy_containers" in data

def test_create_container_validation_errors():
    response = client.post("/api/containers", json={
        "name": "invalid name with spaces!",
        "image": "nginx"
    })
    assert response.status_code == 422

    response = client.post("/api/containers", json={
        "name": "valid-name",
        "image": "nginx",
        "port": 999999
    })
    assert response.status_code == 422

def test_container_not_found():
    response = client.get("/api/containers/non-existent-id")
    assert response.status_code == 404

def test_monitoring_endpoint_reports_unavailable_data(monkeypatch):
    monkeypatch.setattr(
        nagios_manager,
        "read_services",
        lambda: (False, "Nagios status file is unavailable.", []),
    )

    response = client.get("/api/monitoring")

    assert response.status_code == 200
    data = response.json()
    assert data["available"] is False
    assert data["services"] == []
    assert "unavailable" in data["detail"]
    alerts_response = client.get("/api/monitoring/alerts")
    assert alerts_response.status_code == 200
    assert alerts_response.json()["available"] is False
    assert alerts_response.json()["alerts"] == []

def test_deployment_endpoint_records_fixed_action(monkeypatch):
    def create_deployment(db, action):
        deployment = DeploymentModel(
            action=action,
            status="queued",
            logs="",
        )
        db.add(deployment)
        db.commit()
        db.refresh(deployment)
        return deployment

    monkeypatch.setattr(ansible_manager, "start_deployment", create_deployment)
    response = client.post("/api/deployments", json={"action": "deploy"})

    assert response.status_code == 202
    assert response.json()["action"] == "deploy"
    assert response.json()["status"] == "queued"

def test_deployment_endpoint_rejects_arbitrary_actions():
    response = client.post(
        "/api/deployments",
        json={"action": "whoami"},
    )

    assert response.status_code == 422
