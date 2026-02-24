"""Geospatial Endpoints"""
from fastapi import APIRouter, HTTPException, Depends, Query
from uuid import UUID
from datetime import datetime

from app.api.deps import (
    RequestContext,
    check_permission,
    get_db_connection,
    get_redis_client,
)
from app.core.permissions import Permission
from app.domains.geospatial.repository import GeospatialRepository

router = APIRouter()


async def get_geo_repo(
    db=Depends(get_db_connection),
    redis=Depends(get_redis_client),
) -> GeospatialRepository:
    return GeospatialRepository(db=db, redis=redis)


@router.get(
    "/nearby",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def find_nearby_vehicles(
    latitude: float = Query(...),
    longitude: float = Query(...),
    radius_km: float = Query(5.0),
    context: RequestContext = Depends(RequestContext),
    repo: GeospatialRepository = Depends(get_geo_repo)
):
    """Find vehicles within a radius of coordinates."""
    try:
        vehicles = await repo.find_nearby_vehicles(
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            fleet_id=context.tenant_id,
        )
        return {
            "center": {"latitude": latitude, "longitude": longitude},
            "radius_km": radius_km,
            "vehicles": vehicles,
            "total": len(vehicles)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/geofence/check",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def check_geofence(
    request: dict,
    context: RequestContext = Depends(RequestContext),
    repo: GeospatialRepository = Depends(get_geo_repo),
    db=Depends(get_db_connection),
):
    """Check if vehicle is inside geofence."""
    try:
        vehicle_id = request.get("vehicle_id")
        center_lat = request.get("center_latitude")
        center_lng = request.get("center_longitude")
        radius_km = request.get("radius_km", 5.0)

        if center_lat is None or center_lng is None:
            raise HTTPException(status_code=422, detail="center_latitude and center_longitude are required")

        point_lat = request.get("latitude")
        point_lng = request.get("longitude")
        if vehicle_id and (point_lat is None or point_lng is None):
            vehicle_uuid = UUID(vehicle_id)
            latest = await db.fetchrow(
                """
                SELECT latitude, longitude
                FROM vehicle_telemetry
                WHERE vehicle_id = $1 AND fleet_id = $2
                ORDER BY timestamp DESC
                LIMIT 1
                """,
                vehicle_uuid,
                context.tenant_id,
            )
            if latest:
                point_lat = latest["latitude"]
                point_lng = latest["longitude"]

        if point_lat is None or point_lng is None:
            raise HTTPException(
                status_code=422,
                detail="Provide latitude/longitude or a vehicle_id with existing telemetry",
            )

        inside = await repo.check_geofence(
            latitude=float(point_lat),
            longitude=float(point_lng),
            center_latitude=float(center_lat),
            center_longitude=float(center_lng),
            radius_km=float(radius_km),
        )
        
        return {
            "vehicle_id": vehicle_id,
            "inside_geofence": inside,
            "geofence": {
                "center": {"latitude": center_lat, "longitude": center_lng},
                "radius_km": radius_km
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/geofences",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def list_geofences(
    context: RequestContext = Depends(RequestContext),
    repo: GeospatialRepository = Depends(get_geo_repo)
):
    """List available geofences for fleet operations."""
    try:
        items = await repo.get_geofences(context.tenant_id)
        return {"items": items, "total": len(items)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/route",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_vehicle_route(
    vehicle_id: str = Query(...),
    start_date: str = Query(...),
    end_date: str = Query(...),
    context: RequestContext = Depends(RequestContext),
    repo: GeospatialRepository = Depends(get_geo_repo)
):
    """Get vehicle route for a date range."""
    try:
        start_time = datetime.fromisoformat(start_date)
        end_time = datetime.fromisoformat(end_date)
        vehicle_uuid = UUID(vehicle_id)
        route_data = await repo.get_vehicle_route(
            vehicle_id=vehicle_uuid,
            start_time=start_time,
            end_time=end_time,
            fleet_id=context.tenant_id,
        )
        route = route_data.get("segments", [])
        return {
            "vehicle_id": vehicle_id,
            "start_date": start_date,
            "end_date": end_date,
            "route": route,
            "total_points": len(route)
        }
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
