from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import MonitoringCheckModel, RecoveryEventModel
from backend.app.schemas import (
    MonitoringHistoryResponse,
    MonitoringAlertsResponse,
    MonitoringResponse,
    RecoveryEventResponse,
    ServiceAlertResponse,
)
from backend.app.services.nagios_manager import nagios_manager

router = APIRouter(prefix="/api", tags=["monitoring"])


@router.get("/monitoring", response_model=MonitoringResponse)
def get_monitoring(db: Session = Depends(get_db)):
    return nagios_manager.collect(db)


@router.get("/monitoring/alerts", response_model=MonitoringAlertsResponse)
def get_alerts(db: Session = Depends(get_db)):
    snapshot = nagios_manager.collect(db)
    return {
        "available": snapshot["available"],
        "detail": snapshot["detail"],
        "alerts": snapshot["alerts"] if snapshot["available"] else [],
    }


@router.get("/monitoring/history", response_model=List[MonitoringHistoryResponse])
def get_monitoring_history(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return db.query(MonitoringCheckModel).order_by(
        MonitoringCheckModel.recorded_at.desc()
    ).limit(limit).all()


@router.get("/recovery/events", response_model=List[RecoveryEventResponse])
def get_recovery_events(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return db.query(RecoveryEventModel).order_by(
        RecoveryEventModel.timestamp.desc()
    ).limit(limit).all()
