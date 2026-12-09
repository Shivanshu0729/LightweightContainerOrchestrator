import logging
import os
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from backend.app.config import settings
from backend.app.models import MonitoringCheckModel, ServiceAlertModel
from sqlalchemy.orm import Session

logger = logging.getLogger("orchestrator.nagios")

NAGIOS_STATES = {
    0: "UP",
    1: "WARNING",
    2: "DOWN",
    3: "UNKNOWN",
}


class NagiosManager:
    def __init__(self, status_file: Optional[str] = None):
        self.status_file = status_file or settings.NAGIOS_STATUS_FILE
        self._collect_lock = threading.Lock()

    @staticmethod
    def _parse_service_blocks(status_text: str) -> List[Dict[str, str]]:
        services: List[Dict[str, str]] = []
        current: Optional[Dict[str, str]] = None
        for line in status_text.splitlines():
            stripped = line.strip()
            if current is None:
                if stripped == "servicestatus {":
                    current = {}
                continue
            if stripped == "}":
                services.append(current)
                current = None
            elif "=" in stripped:
                key, value = stripped.split("=", 1)
                current[key.strip()] = value.strip()
        return services

    @staticmethod
    def _format_service(fields: Dict[str, str]) -> Optional[Dict[str, Any]]:
        host_name = fields.get("host_name")
        description = fields.get("service_description")
        if not host_name or not description:
            return None

        try:
            state = int(fields.get("current_state", "3"))
        except ValueError:
            state = 3
        response = fields.get("plugin_output", "")
        long_output = fields.get("long_plugin_output", "")
        if long_output:
            response = f"{response}\n{long_output}".strip()

        try:
            check_epoch = int(fields.get("last_check", "0"))
            last_check = datetime.utcfromtimestamp(check_epoch) if check_epoch > 0 else None
        except (ValueError, OverflowError, OSError):
            last_check = None

        return {
            "service_key": f"{host_name}/{description}",
            "host_name": host_name,
            "service_description": description,
            "status": NAGIOS_STATES.get(state, "UNKNOWN"),
            "response": response,
            "last_check": last_check,
        }

    def read_services(self) -> Tuple[bool, Optional[str], List[Dict[str, Any]]]:
        try:
            file_stat = os.stat(self.status_file)
            age = max(0, datetime.utcnow().timestamp() - file_stat.st_mtime)
            if age > settings.NAGIOS_STATUS_MAX_AGE_SECONDS:
                return False, (
                    f"Nagios status data is stale ({int(age)} seconds old; "
                    f"maximum is {settings.NAGIOS_STATUS_MAX_AGE_SECONDS} seconds)."
                ), []
            with open(self.status_file, "r", encoding="utf-8") as status_file:
                status_text = status_file.read()
        except FileNotFoundError:
            return False, f"Nagios status file is unavailable: {self.status_file}", []
        except (OSError, UnicodeError) as exc:
            logger.warning("Unable to read Nagios status file: %s", exc)
            return False, f"Unable to read Nagios status data: {exc}", []

        if not any(line.strip() == "programstatus {" for line in status_text.splitlines()):
            return False, "Nagios status data is incomplete or malformed.", []

        service_blocks = self._parse_service_blocks(status_text)
        services = [
            service
            for fields in service_blocks
            if (service := self._format_service(fields)) is not None
        ]
        service_count = sum(
            1 for line in status_text.splitlines()
            if line.strip() == "servicestatus {"
        )
        if service_count != len(service_blocks) or len(services) != len(service_blocks):
            return False, "Nagios status data contains an incomplete service record.", []
        return True, None, services

    def collect(self, db: Session) -> Dict[str, Any]:
        with self._collect_lock:
            return self._collect(db)

    def _collect(self, db: Session) -> Dict[str, Any]:
        available, detail, services = self.read_services()
        if available:
            for service in services:
                latest = db.query(MonitoringCheckModel).filter(
                    MonitoringCheckModel.service_key == service["service_key"]
                ).order_by(MonitoringCheckModel.recorded_at.desc()).first()
                if (
                    latest is None
                    or latest.status != service["status"]
                    or latest.response != service["response"]
                    or latest.last_check != service["last_check"]
                ):
                    db.add(MonitoringCheckModel(**service))

                alert = db.query(ServiceAlertModel).filter(
                    ServiceAlertModel.service_key == service["service_key"]
                ).first()
                if service["status"] == "UP":
                    if alert and alert.active:
                        alert.active = False
                        alert.resolved_at = datetime.utcnow()
                elif alert is None:
                    db.add(ServiceAlertModel(
                        service_key=service["service_key"],
                        status=service["status"],
                        details=service["response"],
                        active=True,
                    ))
                elif (
                    not alert.active
                    or alert.status != service["status"]
                    or alert.details != service["response"]
                ):
                    alert.status = service["status"]
                    alert.details = service["response"]
                    alert.active = True
                    alert.resolved_at = None
                    alert.updated_at = datetime.utcnow()
            db.commit()

        active_service_keys = {service["service_key"] for service in services}
        alerts = db.query(ServiceAlertModel).filter(
            ServiceAlertModel.active.is_(True)
        ).order_by(ServiceAlertModel.updated_at.desc()).all()
        if not available:
            alerts = []
        else:
            alerts = [
                alert for alert in alerts
                if alert.service_key in active_service_keys
            ]
        history = db.query(MonitoringCheckModel).order_by(
            MonitoringCheckModel.recorded_at.desc()
        ).limit(50).all()

        return {
            "available": available,
            "detail": detail,
            "checked_at": datetime.utcnow() if available else None,
            "services": services if available else [],
            "alerts": alerts,
            "history": history,
        }


nagios_manager = NagiosManager()
