"""Fleet Endpoints"""
from fastapi import APIRouter, HTTPException, Depends, Query
from uuid import UUID
from datetime import timezone

from app.api.deps import (
    RequestContext,
    check_permission,
    get_db_connection,
    get_redis_client
)
from app.api.v1.utils.time_ranges import period_to_window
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
    repo: FleetRepository = Depends(get_fleet_repo),
    db=Depends(get_db_connection),
):
    """Get fleet summary (vehicle count, active vehicles, etc)."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    fleet_uuid = UUID(fleet_id)

    summary = await repo.get_fleet_summary(fleet_uuid)
    if not summary:
        raise HTTPException(status_code=404, detail="Fleet not found")

    live = await db.fetchrow(
        """
        WITH latest AS (
            SELECT DISTINCT ON (vehicle_id)
                vehicle_id, is_moving, fuel_pct
            FROM vehicle_telemetry
            WHERE fleet_id = $1
              AND timestamp >= (NOW() - INTERVAL '15 minutes')
            ORDER BY vehicle_id, timestamp DESC
        )
        SELECT
            COUNT(*) AS telemetry_total_vehicles,
            COUNT(*) FILTER (WHERE is_moving) AS telemetry_active_vehicles,
            COALESCE(AVG(fuel_pct), 0) AS avg_fuel_level
        FROM latest
        """,
        fleet_uuid,
    )

    payload = summary.model_dump()
    telemetry_total_vehicles = int(live["telemetry_total_vehicles"] or 0)
    telemetry_active_vehicles = int(live["telemetry_active_vehicles"] or 0)

    payload["total_vehicles"] = max(int(payload["total_vehicles"]), telemetry_total_vehicles)
    payload["active_vehicles"] = max(int(payload["active_vehicles"]), telemetry_active_vehicles)
    if payload["active_vehicles"] > payload["total_vehicles"]:
        payload["active_vehicles"] = payload["total_vehicles"]
    payload["inactive_vehicles"] = max(0, int(payload["total_vehicles"]) - int(payload["active_vehicles"]))
    payload["vehicles_in_motion"] = telemetry_active_vehicles
    payload["avg_fuel_level"] = round(float(live["avg_fuel_level"] or 0), 2)
    payload["last_updated"] = summary.last_updated.astimezone(timezone.utc).isoformat()
    return payload


@router.get("/{fleet_id}/statistics", dependencies=[Depends(check_permission(Permission.FLEET_READ))])
async def get_fleet_statistics(
    fleet_id: str,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    db=Depends(get_db_connection),
):
    """Get fleet statistics."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    fleet_uuid = UUID(fleet_id)
    normalized_period, start_time, end_time = period_to_window(period)

    metrics = await db.fetchrow(
        """
        WITH per_vehicle AS (
            SELECT
                vehicle_id,
                GREATEST(MAX(odometer_km) - MIN(odometer_km), 0) AS distance_km
            FROM vehicle_telemetry
            WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
            GROUP BY vehicle_id
        )
        SELECT
            COALESCE(SUM(distance_km), 0) AS total_distance_km,
            COALESCE(AVG(t.speed_kmh), 0) AS average_speed_kmh,
            COALESCE(COUNT(*) FILTER (WHERE t.engine_on), 0) * (5.0 / 3600.0) AS total_active_hours,
            COALESCE(AVG(t.fuel_pct), 0) AS avg_fuel_consumption
        FROM vehicle_telemetry t
        LEFT JOIN per_vehicle pv ON t.vehicle_id = pv.vehicle_id
        WHERE t.fleet_id = $1 AND t.timestamp BETWEEN $2 AND $3
        """,
        fleet_uuid,
        start_time,
        end_time,
    )
    alert_count = await db.fetchval(
        """
        SELECT COUNT(*)
        FROM vehicle_alerts
        WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
        """,
        fleet_uuid,
        start_time,
        end_time,
    )

    return {
        "fleet_id": fleet_id,
        "period": normalized_period,
        "total_distance_km": round(float(metrics["total_distance_km"] or 0), 2),
        "avg_fuel_consumption": round(float(metrics["avg_fuel_consumption"] or 0), 2),
        "total_active_hours": round(float(metrics["total_active_hours"] or 0), 2),
        "average_speed_kmh": round(float(metrics["average_speed_kmh"] or 0), 2),
        "total_alerts": int(alert_count or 0),
    }
