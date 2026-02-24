"""Alert Endpoints"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Optional
from uuid import UUID

from app.api.deps import (
    get_request_context,
    RequestContext,
    check_permission,
    get_db_connection,
    get_redis_client
)
from app.core.permissions import Permission
from app.domains.monitoring.repository import AlertRepository
from app.models.common import PaginationParams as CommonPaginationParams
from app.models.common import DateRangeFilter
from app.api.v1.utils.time_ranges import period_to_window

router = APIRouter()


async def get_alert_repo(
    db=Depends(get_db_connection),
    redis=Depends(get_redis_client)
) -> AlertRepository:
    return AlertRepository(db=db, redis=redis)


@router.get("", dependencies=[Depends(check_permission(Permission.ALERTS_READ))])
async def list_alerts(
    context: RequestContext = Depends(RequestContext),
    status_filter: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    repo: AlertRepository = Depends(get_alert_repo)
):
    """List all alerts with optional status filter."""
    try:
        result = await repo.get_alerts(
            fleet_id=context.tenant_id,
            acknowledged=False if status_filter == "active" else None,
            pagination=CommonPaginationParams(page=page, limit=limit)
        )
        return {
            "items": result.items,
            "total": result.total,
            "page": result.page,
            "limit": result.limit,
            "pages": result.total_pages
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/queue", dependencies=[Depends(check_permission(Permission.ALERTS_READ))])
async def get_alert_queue(
    high_priority_age_minutes: int = Query(15, ge=1, le=240),
    limit: int = Query(100, ge=10, le=500),
    context: RequestContext = Depends(RequestContext),
    repo: AlertRepository = Depends(get_alert_repo),
):
    """Get categorized alert queue for operations monitoring."""
    try:
        return await repo.get_alert_queue(
            fleet_id=context.tenant_id,
            high_priority_age_minutes=high_priority_age_minutes,
            limit=limit,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{alert_id:int}", dependencies=[Depends(check_permission(Permission.ALERTS_READ))])
async def get_alert(
    alert_id: int,
    context: RequestContext = Depends(RequestContext),
    repo: AlertRepository = Depends(get_alert_repo)
):
    """Get alert details."""
    try:
        alert = await repo.get_alert(alert_id, context.tenant_id)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        return alert.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/{alert_id:int}/acknowledge",
    dependencies=[Depends(check_permission(Permission.ALERTS_ACKNOWLEDGE))]
)
async def acknowledge_alert(
    alert_id: int,
    request: dict,
    context: RequestContext = Depends(RequestContext),
    repo: AlertRepository = Depends(get_alert_repo)
):
    """Acknowledge an alert."""
    try:
        notes = request.get("notes", "")
        result = await repo.acknowledge_alert(
            alert_id,
            context.tenant_id,
            context.user_id,
            notes
        )
        if not result:
            raise HTTPException(status_code=404, detail="Alert not found")
        return {"success": True, "message": "Alert acknowledged"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/vehicles/{vehicle_id}",
    dependencies=[Depends(check_permission(Permission.ALERTS_READ))]
)
async def get_vehicle_alerts(
    vehicle_id: str,
    context: RequestContext = Depends(RequestContext),
    repo: AlertRepository = Depends(get_alert_repo)
):
    """Get all alerts for a specific vehicle."""
    try:
        result = await repo.get_alerts(
            fleet_id=context.tenant_id,
            vehicle_id=UUID(vehicle_id),
            pagination=CommonPaginationParams(page=1, limit=20)
        )
        return {"items": result.items, "total": result.total, "vehicle_id": vehicle_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats", dependencies=[Depends(check_permission(Permission.ALERTS_READ))])
async def get_alert_statistics(
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    repo: AlertRepository = Depends(get_alert_repo),
):
    """Get alert statistics."""
    normalized_period, start_time, end_time = period_to_window(period)
    stats = await repo.get_alert_statistics(
        fleet_id=context.tenant_id,
        date_range=DateRangeFilter(start_date=start_time, end_date=end_time),
    )

    return {
        "period": normalized_period,
        "total_alerts": stats.total_alerts,
        "active_alerts": stats.unresolved_alerts,
        "acknowledged_alerts": stats.resolved_alerts,
        "critical_alerts": stats.critical_alerts,
        "warning_alerts": stats.warning_alerts,
        "info_alerts": stats.info_alerts,
        "period_start": stats.period_start,
        "period_end": stats.period_end,
    }
