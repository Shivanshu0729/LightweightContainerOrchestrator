from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import DeploymentModel
from backend.app.schemas import DeploymentCreateRequest, DeploymentResponse
from backend.app.services.ansible_manager import ansible_manager

router = APIRouter(prefix="/api/deployments", tags=["deployments"])


@router.post("", response_model=DeploymentResponse, status_code=status.HTTP_202_ACCEPTED)
def create_deployment(
    payload: DeploymentCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        return ansible_manager.start_deployment(db, payload.action)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("", response_model=List[DeploymentResponse])
def list_deployments(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return db.query(DeploymentModel).order_by(
        DeploymentModel.created_at.desc()
    ).limit(limit).all()


@router.get("/{deployment_id}", response_model=DeploymentResponse)
def get_deployment(deployment_id: str, db: Session = Depends(get_db)):
    deployment = db.query(DeploymentModel).filter(
        DeploymentModel.id == deployment_id
    ).first()
    if not deployment:
        raise HTTPException(status_code=404, detail="Deployment not found.")
    return deployment
