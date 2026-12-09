import logging
import threading
from datetime import datetime
from typing import Literal
from docker.errors import DockerException
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.models import DeploymentModel
from backend.app.services.docker_manager import docker_manager

logger = logging.getLogger("orchestrator.ansible")

DeploymentAction = Literal["deploy", "restart"]


class AnsibleManager:
    def __init__(self):
        self._lock = threading.Lock()

    def start_deployment(self, db: Session, action: DeploymentAction) -> DeploymentModel:
        if action not in ("deploy", "restart"):
            raise ValueError("Unsupported Ansible action.")

        with self._lock:
            active = db.query(DeploymentModel).filter(
                DeploymentModel.status.in_(["queued", "running"])
            ).first()
            if active:
                raise RuntimeError("An Ansible deployment is already in progress.")

            deployment = DeploymentModel(action=action, status="queued")
            db.add(deployment)
            db.commit()
            db.refresh(deployment)
            deployment_id = deployment.id

            thread = threading.Thread(
                target=self._execute,
                args=(deployment_id, action),
                name=f"ansible-deployment-{deployment_id}",
                daemon=True,
            )
            thread.start()
            return deployment

    def _execute(self, deployment_id: str, action: DeploymentAction) -> None:
        db = SessionLocal()
        try:
            deployment = db.query(DeploymentModel).filter(
                DeploymentModel.id == deployment_id
            ).first()
            if not deployment:
                logger.error("Queued Ansible deployment %s disappeared from SQLite.", deployment_id)
                return

            deployment.status = "running"
            deployment.started_at = datetime.utcnow()
            db.commit()

            try:
                exit_code, output = self._run_playbook(action)
                deployment.logs = output[-500_000:]
                if exit_code == 0:
                    deployment.status = "succeeded"
                    deployment.error = None
                else:
                    deployment.status = "failed"
                    deployment.error = f"Ansible playbook exited with code {exit_code}."
            except Exception as exc:
                logger.exception("Ansible deployment %s failed.", deployment_id)
                deployment.status = "failed"
                deployment.error = str(exc)
                deployment.logs = (deployment.logs + f"\n{exc}")[-500_000:]
            deployment.finished_at = datetime.utcnow()
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not persist Ansible deployment %s.", deployment_id)
        finally:
            db.close()

    @staticmethod
    def _run_playbook(action: DeploymentAction) -> tuple[int, str]:
        try:
            runner = docker_manager.get_client().containers.get(
                settings.ANSIBLE_RUNNER_CONTAINER
            )
            runner.reload()
        except (DockerException, RuntimeError) as exc:
            raise RuntimeError(
                "The Ansible runner container is unavailable. Start the project with "
                "Docker Compose before triggering deployments."
            ) from exc

        if runner.status != "running":
            raise RuntimeError(
                f"The Ansible runner container is {runner.status}, not running."
            )

        command = [
            "timeout",
            f"{settings.ANSIBLE_TIMEOUT_SECONDS}s",
            "ansible-playbook",
            "-i",
            "/workspace/ansible/inventory.ini",
            "/workspace/ansible/playbooks/deploy.yml",
            "--tags",
            action,
        ]
        result = runner.exec_run(
            command,
            workdir="/workspace",
            demux=False,
            user="root",
        )
        output = result.output or b""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        exit_code = result.exit_code
        if exit_code is None:
            raise RuntimeError("Docker did not return an Ansible execution status.")
        if exit_code == 124:
            output += "\nAnsible execution exceeded the configured timeout."
        return exit_code, output

    @staticmethod
    def mark_interrupted_deployments() -> None:
        db = SessionLocal()
        try:
            running = db.query(DeploymentModel).filter(
                DeploymentModel.status.in_(["queued", "running"])
            ).all()
            now = datetime.utcnow()
            for deployment in running:
                deployment.status = "failed"
                deployment.error = "Backend restarted before the deployment finished."
                deployment.finished_at = now
            db.commit()
        finally:
            db.close()


ansible_manager = AnsibleManager()
