"""Fleet Endpoints"""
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
from app.domains.fleet.repository import FleetRepository

router = APIRouter()


async def get_fleet_repo(
    db=Depends(get_db_connection),
    redis=Depends(get_redis_client)
) -> FleetRepository:
    return FleetRepository(db=db, redis=redis)


def _ensure_same_tenant_or_admin(fleet_id: str, context: RequestContext) -> None:
    """Block cross-tenant access for non-super-admin users."""
    if not context.is_super_admin() and str(context.tenant_id) != fleet_id:
        raise HTTPException(status_code=403, detail="Cannot access another tenant fleet")


@router.get("", dependencies=[Depends(check_permission(Permission.FLEET_READ))])
async def list_fleets(
    context: RequestContext = Depends(RequestContext),
    repo: FleetRepository = Depends(get_fleet_repo)
):
    """List all fleets. SUPER_ADMIN sees all; others see only their fleet."""
    try:
        if context.is_super_admin():
            all_fleets = await repo.get_all_fleets()
            items = [f.model_dump() for f in all_fleets]
            return {"items": items, "total": len(items)}
        fleet = await repo.get_fleet(context.tenant_id)
        fleets = [fleet.model_dump()] if fleet else []
        return {"items": fleets, "total": len(fleets)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{fleet_id}", dependencies=[Depends(check_permission(Permission.FLEET_READ))])
async def get_fleet(
    fleet_id: str,
    context: RequestContext = Depends(RequestContext),
    repo: FleetRepository = Depends(get_fleet_repo)
):
    """Get fleet details."""
    try:
        _ensure_same_tenant_or_admin(fleet_id, context)

        fleet = await repo.get_fleet(UUID(fleet_id))
        if not fleet:
            raise HTTPException(status_code=404, detail="Fleet not found")
        return fleet.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{fleet_id}/summary", dependencies=[Depends(check_permission(Permission.FLEET_READ))])
async def get_fleet_summary(
    fleet_id: str,
    context: RequestContext = Depends(RequestContext),
    repo: FleetRepository = Depends(get_fleet_repo)
):
    """Get fleet summary (vehicle count, active vehicles, etc)."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    return {
        "fleet_id": fleet_id,
        "total_vehicles": 15,
        "active_vehicles": 12,
        "inactive_vehicles": 3,
        "total_distance_km": 1250.5,
        "avg_fuel_level": 65.4,
        "total_drivers": 20
    }


@router.get("/{fleet_id}/statistics", dependencies=[Depends(check_permission(Permission.FLEET_READ))])
async def get_fleet_statistics(
    fleet_id: str,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
):
    """Get fleet statistics."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    return {
        "fleet_id": fleet_id,
        "period": period,
        "total_distance_km": 450.8,
        "avg_fuel_consumption": 8.5,
        "total_active_hours": 48.5,
        "average_speed_kmh": 45.2,
        "total_alerts": 5
    }
