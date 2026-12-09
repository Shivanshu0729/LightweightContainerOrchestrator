import asyncio
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.app.database import get_db
from backend.app.models import ContainerModel, DeploymentModel
from backend.app.schemas import SystemStatsResponse
from backend.app.services.docker_manager import docker_manager
from backend.app.services.nagios_manager import nagios_manager
from backend.app.workers.monitor import monitor_worker

router = APIRouter(prefix="/api/system", tags=["system"])

@router.get("/stats", response_model=SystemStatsResponse)
def get_system_stats(db: Session = Depends(get_db)):
    containers = db.query(ContainerModel).all()
    total = len(containers)
    running = sum(1 for c in containers if c.actual_status == "running")
    healthy = sum(1 for c in containers if c.health_status == "healthy")
    unhealthy = sum(1 for c in containers if c.health_status == "unhealthy")
    failed = sum(1 for c in containers if c.actual_status in ["restart_failed", "error", "dead"])
    stopped = sum(1 for c in containers if c.actual_status == "stopped")
    total_restarts = sum(c.restart_count for c in containers)

    connected = docker_manager.is_connected()
    version_info = docker_manager.get_version_info() if connected else {}
    monitoring = nagios_manager.collect(db)
    latest_deployment = db.query(DeploymentModel).order_by(
        DeploymentModel.created_at.desc()
    ).first()
    healthy_services = None
    failed_services = None
    active_alerts = None
    if monitoring["available"]:
        healthy_services = sum(1 for service in monitoring["services"] if service["status"] == "UP")
        failed_services = sum(1 for service in monitoring["services"] if service["status"] == "DOWN")
        active_alerts = len(monitoring["alerts"])

    return SystemStatsResponse(
        total_containers=total,
        running_containers=running,
        healthy_containers=healthy,
        unhealthy_containers=unhealthy,
        failed_containers=failed,
        total_restarts=total_restarts,
        docker_connected=connected,
        docker_version=version_info.get("Version"),
        stopped_containers=stopped,
        healthy_services=healthy_services,
        failed_services=failed_services,
        active_alerts=active_alerts,
        last_deployment_at=latest_deployment.created_at if latest_deployment else None,
    )

@router.get("/stream")
async def event_stream():
    queue = monitor_worker.subscribe()

    async def event_generator():
        try:
            yield "data: connected\n\n"
            while True:
                data = await queue.get()
                yield f"data: {data}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            monitor_worker.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
