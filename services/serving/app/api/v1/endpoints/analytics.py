"""Analytics Endpoints"""
from uuid import UUID
from fastapi import APIRouter, HTTPException, Depends, Query

from app.api.deps import RequestContext, check_permission, get_db_connection
from app.api.v1.utils.time_ranges import period_to_window
from app.core.permissions import Permission

router = APIRouter()


def _ensure_same_tenant_or_admin(fleet_id: UUID, context: RequestContext) -> None:
    if not context.is_super_admin() and context.tenant_id != fleet_id:
        raise HTTPException(status_code=403, detail="Cannot access another tenant fleet")


@router.get(
    "/fleet/{fleet_id}/overview",
    dependencies=[Depends(check_permission(Permission.ANALYTICS_READ))]
)
async def get_fleet_overview(
    fleet_id: UUID,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    db=Depends(get_db_connection),
):
    """Get fleet overview metrics."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    normalized_period, start_time, end_time = period_to_window(period)

    query = """
        WITH per_vehicle AS (
            SELECT
                vehicle_id,
                GREATEST(MAX(odometer_km) - MIN(odometer_km), 0) AS distance_km,
                GREATEST(MAX(fuel_pct) - MIN(fuel_pct), 0) AS fuel_drop_pct
            FROM vehicle_telemetry
            WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
            GROUP BY vehicle_id
        ),
        telemetry_window AS (
            SELECT speed_kmh, engine_on
            FROM vehicle_telemetry
            WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
        )
        SELECT
            COALESCE((SELECT SUM(distance_km) FROM per_vehicle), 0) AS total_distance_km,
            COALESCE((SELECT AVG(speed_kmh) FROM telemetry_window), 0) AS avg_speed_kmh,
            COALESCE((SELECT COUNT(*) FILTER (WHERE engine_on) FROM telemetry_window), 0) * (5.0 / 3600.0) AS total_active_hours,
            COALESCE(
                (SELECT SUM(distance_km) FROM per_vehicle) /
                NULLIF((SELECT SUM((fuel_drop_pct / 100.0) * 60.0) FROM per_vehicle), 0),
                0
            ) AS fuel_efficiency_km_per_liter
    """
    metrics = await db.fetchrow(query, fleet_id, start_time, end_time)
    total_vehicles = await db.fetchval("SELECT COUNT(*) FROM vehicles WHERE fleet_id = $1", fleet_id)
    active_vehicles = await db.fetchval(
        """
        SELECT COUNT(DISTINCT vehicle_id)
        FROM vehicle_telemetry
        WHERE fleet_id = $1 AND timestamp >= NOW() - INTERVAL '60 seconds'
        """,
        fleet_id,
    )

    return {
        "fleet_id": str(fleet_id),
        "period": normalized_period,
        "total_distance_km": round(float(metrics["total_distance_km"] or 0), 2),
        "avg_speed_kmh": round(float(metrics["avg_speed_kmh"] or 0), 2),
        "total_active_hours": round(float(metrics["total_active_hours"] or 0), 2),
        "fuel_efficiency_km_per_liter": round(float(metrics["fuel_efficiency_km_per_liter"] or 0), 2),
        "total_vehicles": int(total_vehicles or 0),
        "active_vehicles": int(active_vehicles or 0),
    }


@router.get(
    "/fleet/{fleet_id}/fuel",
    dependencies=[Depends(check_permission(Permission.ANALYTICS_READ))]
)
async def get_fuel_analytics(
    fleet_id: UUID,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    db=Depends(get_db_connection),
):
    """Get fuel consumption analytics."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    normalized_period, start_time, end_time = period_to_window(period)

    efficiency_query = """
        WITH per_vehicle AS (
            SELECT
                vehicle_id,
                GREATEST(MAX(odometer_km) - MIN(odometer_km), 0) AS distance_km,
                GREATEST(MAX(fuel_pct) - MIN(fuel_pct), 0) AS fuel_drop_pct
            FROM vehicle_telemetry
            WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
            GROUP BY vehicle_id
        ), scored AS (
            SELECT
                vehicle_id,
                distance_km,
                (fuel_drop_pct / 100.0) * 60.0 AS fuel_consumed_liters,
                COALESCE(distance_km / NULLIF((fuel_drop_pct / 100.0) * 60.0, 0), 0) AS efficiency_km_per_liter
            FROM per_vehicle
        )
        SELECT
            COALESCE(SUM(fuel_consumed_liters), 0) AS total_fuel_consumed,
            COALESCE(AVG(fuel_consumed_liters), 0) AS avg_fuel_per_vehicle,
            (SELECT vehicle_id::text FROM scored ORDER BY efficiency_km_per_liter DESC NULLS LAST LIMIT 1) AS most_efficient_vehicle,
            (SELECT vehicle_id::text FROM scored ORDER BY efficiency_km_per_liter ASC NULLS LAST LIMIT 1) AS least_efficient_vehicle
        FROM scored
    """
    efficiency = await db.fetchrow(efficiency_query, fleet_id, start_time, end_time)

    midpoint = start_time + (end_time - start_time) / 2
    trend_query = """
        WITH halves AS (
            SELECT
                CASE
                    WHEN timestamp < $4 THEN 'first'
                    ELSE 'second'
                END AS half,
                GREATEST(MAX(odometer_km) - MIN(odometer_km), 0) AS distance_km,
                GREATEST(MAX(fuel_pct) - MIN(fuel_pct), 0) AS fuel_drop_pct
            FROM vehicle_telemetry
            WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
            GROUP BY half, vehicle_id
        )
        SELECT
            half,
            COALESCE(SUM(distance_km) / NULLIF(SUM((fuel_drop_pct / 100.0) * 60.0), 0), 0) AS efficiency
        FROM halves
        GROUP BY half
    """
    trend_rows = await db.fetch(trend_query, fleet_id, start_time, end_time, midpoint)
    trend_map = {row["half"]: float(row["efficiency"] or 0) for row in trend_rows}
    first = trend_map.get("first", 0)
    second = trend_map.get("second", 0)
    if second > first * 1.02:
        trend = "improving"
    elif first > second * 1.02:
        trend = "declining"
    else:
        trend = "stable"

    return {
        "fleet_id": str(fleet_id),
        "period": normalized_period,
        "total_fuel_consumed": round(float(efficiency["total_fuel_consumed"] or 0), 2),
        "avg_fuel_per_vehicle": round(float(efficiency["avg_fuel_per_vehicle"] or 0), 2),
        "most_efficient_vehicle": efficiency["most_efficient_vehicle"],
        "least_efficient_vehicle": efficiency["least_efficient_vehicle"],
        "efficiency_trend": trend,
    }


@router.get(
    "/fleet/{fleet_id}/drivers",
    dependencies=[Depends(check_permission(Permission.ANALYTICS_READ))]
)
async def get_driver_analytics(
    fleet_id: UUID,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    db=Depends(get_db_connection),
):
    """Get driver performance analytics."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    normalized_period, start_time, end_time = period_to_window(period)

    stats = await db.fetchrow(
        """
        SELECT
            COUNT(*) AS total_drivers,
            COALESCE(AVG(rating), 0) AS avg_rating,
            COUNT(*) FILTER (WHERE status = 'on_duty') AS safe_driving_drivers
        FROM drivers
        WHERE fleet_id = $1
        """,
        fleet_id,
    )
    top_performer = await db.fetchrow(
        """
        SELECT driver_id::text AS driver_id, rating
        FROM drivers
        WHERE fleet_id = $1
        ORDER BY rating DESC, total_deliveries DESC
        LIMIT 1
        """,
        fleet_id,
    )
    alert_counters = await db.fetchrow(
        """
        SELECT
            COUNT(*) FILTER (WHERE alert_type = 'speeding') AS speeding_violations,
            COUNT(*) FILTER (WHERE alert_type IN ('harsh_braking', 'hard_brake')) AS harsh_braking_events
        FROM vehicle_alerts
        WHERE fleet_id = $1 AND timestamp BETWEEN $2 AND $3
        """,
        fleet_id,
        start_time,
        end_time,
    )

    return {
        "fleet_id": str(fleet_id),
        "period": normalized_period,
        "total_drivers": int(stats["total_drivers"] or 0),
        "avg_rating": round(float(stats["avg_rating"] or 0), 2),
        "top_performer": {
            "driver_id": (top_performer["driver_id"] if top_performer else None),
            "rating": round(float(top_performer["rating"] or 0), 2) if top_performer else 0,
        },
        "speeding_violations": int(alert_counters["speeding_violations"] or 0),
        "harsh_braking_events": int(alert_counters["harsh_braking_events"] or 0),
        "safe_driving_drivers": int(stats["safe_driving_drivers"] or 0),
    }


@router.get(
    "/fleet/{fleet_id}/heatmap",
    dependencies=[Depends(check_permission(Permission.ANALYTICS_READ))]
)
async def get_location_heatmap(
    fleet_id: UUID,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    db=Depends(get_db_connection),
):
    """Get location heatmap data for visualization."""
    _ensure_same_tenant_or_admin(fleet_id, context)
    normalized_period, start_time, end_time = period_to_window(period)

    hotspots = await db.fetch(
        """
        SELECT
            ROUND(latitude::numeric, 2) AS latitude,
            ROUND(longitude::numeric, 2) AS longitude,
            COUNT(*) AS intensity
        FROM vehicle_telemetry
        WHERE fleet_id = $1
            AND timestamp BETWEEN $2 AND $3
            AND latitude IS NOT NULL
            AND longitude IS NOT NULL
        GROUP BY ROUND(latitude::numeric, 2), ROUND(longitude::numeric, 2)
        ORDER BY intensity DESC
        LIMIT 100
        """,
        fleet_id,
        start_time,
        end_time,
    )

    return {
        "fleet_id": str(fleet_id),
        "period": normalized_period,
        "hotspots": [
            {
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "intensity": int(row["intensity"]),
            }
            for row in hotspots
        ],
    }
