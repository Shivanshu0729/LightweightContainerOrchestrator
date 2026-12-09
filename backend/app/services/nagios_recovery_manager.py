import logging
import time
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, Set
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.models import ContainerModel, EventModel, RecoveryEventModel
from backend.app.services.health_monitor import health_monitor
from backend.app.services.docker_manager import docker_manager

logger = logging.getLogger("orchestrator.nagios-recovery")


class NagiosRecoveryManager:
    def configured_container_names(self) -> Set[str]:
        return {
            name for name in settings.NAGIOS_RECOVERY_MAP.values()
            if isinstance(name, str) and name
        }

    @staticmethod
    def mark_interrupted_recoveries() -> None:
        db = SessionLocal()
        try:
            running = db.query(RecoveryEventModel).filter(
                RecoveryEventModel.status == "running"
            ).all()
            for event in running:
                event.status = "failed"
                event.details = "Backend restarted before recovery verification completed."
            db.commit()
        finally:
            db.close()

    def recover_down_services(
        self, db: Session, services: Iterable[Dict[str, Any]]
    ) -> None:
        mapping = settings.NAGIOS_RECOVERY_MAP
        for service in services:
            if service.get("status") != "DOWN":
                continue
            service_key = service["service_key"]
            container_name = mapping.get(service_key)
            if not container_name:
                continue

            container = db.query(ContainerModel).filter(
                ContainerModel.name == container_name
            ).first()
            if not container:
                logger.warning(
                    "Nagios recovery mapping for %s references unregistered container %s.",
                    service_key,
                    container_name,
                )
                continue
            if container.desired_state != "running" or not container.docker_id:
                continue

            now = datetime.utcnow()
            latest = db.query(RecoveryEventModel).filter(
                RecoveryEventModel.service_key == service_key
            ).order_by(RecoveryEventModel.timestamp.desc()).first()
            latest_container_attempt = db.query(RecoveryEventModel).filter(
                RecoveryEventModel.container_id == container.id
            ).order_by(RecoveryEventModel.timestamp.desc()).first()
            cooldown_event = max(
                (event for event in (latest, latest_container_attempt) if event),
                key=lambda event: event.timestamp,
                default=None,
            )
            if cooldown_event and (
                now - cooldown_event.timestamp
            ).total_seconds() < settings.NAGIOS_RECOVERY_COOLDOWN_SECONDS:
                continue

            recent_attempts = db.query(RecoveryEventModel).filter(
                RecoveryEventModel.container_id == container.id,
                RecoveryEventModel.status.in_(["running", "succeeded", "failed"]),
                RecoveryEventModel.timestamp >= now - timedelta(hours=1),
            ).count()
            if recent_attempts >= settings.NAGIOS_RECOVERY_MAX_ATTEMPTS_PER_HOUR:
                self._record_skipped(
                    db,
                    service_key,
                    container,
                    "Recovery attempt limit reached for the last hour.",
                    now,
                )
                continue

            recovery = RecoveryEventModel(
                service_key=service_key,
                container_id=container.id,
                container_name=container.name,
                status="running",
                details=f"Nagios reported DOWN: {service.get('response', '')}",
                timestamp=now,
            )
            db.add(recovery)
            db.commit()

            previous_state = container.actual_status
            container.restart_count += 1
            container.last_restart_at = now
            try:
                docker_manager.restart(container.docker_id)
                result = self._wait_for_health(container)
                is_recovered = result.is_healthy and result.health_status == "healthy"
                recovery.status = "succeeded" if is_recovered else "failed"
                recovery.details = result.detail or (
                    "Container recovered after Nagios reported DOWN."
                    if is_recovered
                    else "Container did not become healthy after restart."
                )
                container.actual_status = result.actual_status
                container.health_status = result.health_status
                event_type = "NAGIOS_RECOVERY" if is_recovered else "NAGIOS_RECOVERY_FAILED"
                db.add(EventModel(
                    container_id=container.id,
                    event_type=event_type,
                    reason=recovery.details,
                    previous_state=previous_state,
                    new_state=result.health_status,
                    timestamp=datetime.utcnow(),
                ))
            except Exception as exc:
                recovery.status = "failed"
                recovery.details = f"Controlled Docker restart failed: {exc}"
                container.actual_status = "error"
                db.add(EventModel(
                    container_id=container.id,
                    event_type="NAGIOS_RECOVERY_FAILED",
                    reason=recovery.details,
                    previous_state=previous_state,
                    new_state="error",
                    timestamp=datetime.utcnow(),
                ))
                logger.exception("Nagios recovery failed for %s.", service_key)
            db.commit()

    @staticmethod
    def _wait_for_health(container: ContainerModel):
        deadline = time.monotonic() + settings.NAGIOS_RECOVERY_VERIFY_TIMEOUT_SECONDS
        result = health_monitor.check_container_health(container)
        while (
            (not result.is_healthy or result.health_status != "healthy")
            and time.monotonic() < deadline
        ):
            time.sleep(1)
            result = health_monitor.check_container_health(container)
        return result

    @staticmethod
    def _record_skipped(
        db: Session,
        service_key: str,
        container: ContainerModel,
        details: str,
        now: datetime,
    ) -> None:
        db.add(RecoveryEventModel(
            service_key=service_key,
            container_id=container.id,
            container_name=container.name,
            status="skipped",
            details=details,
            timestamp=now,
        ))
        db.commit()


nagios_recovery_manager = NagiosRecoveryManager()
