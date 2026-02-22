"""Geospatial Endpoints"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Optional
from uuid import UUID
from datetime import datetime

from app.api.deps import (
    get_request_context,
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
    # Current repository is a lightweight stub and doesn't require db/redis,
    # but we keep DI shape consistent with other endpoints.
    return GeospatialRepository()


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
        )
        return {
            "center": {"latitude": latitude, "longitude": longitude},
            "radius_km": radius_km,
            "vehicles": vehicles,
            "total": len(vehicles)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/geofence/check",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def check_geofence(
    request: dict,
    context: RequestContext = Depends(RequestContext),
    repo: GeospatialRepository = Depends(get_geo_repo)
):
    """Check if vehicle is inside geofence."""
    try:
        vehicle_id = request.get("vehicle_id")
        center_lat = request.get("center_latitude")
        center_lng = request.get("center_longitude")
        radius_km = request.get("radius_km", 5.0)

        inside = await repo.check_geofence(
            latitude=float(center_lat),
            longitude=float(center_lng),
            geofence_id=UUID(str(context.tenant_id))
        )
        
        return {
            "vehicle_id": vehicle_id,
            "inside_geofence": inside,
            "geofence": {
                "center": {"latitude": center_lat, "longitude": center_lng},
                "radius_km": radius_km
            }
        }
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
        route_data = await repo.get_vehicle_route(
            vehicle_id=UUID(int=0),
            start_time=start_time,
            end_time=end_time,
        )
        route = route_data.get("segments", [])
        return {
            "vehicle_id": vehicle_id,
            "start_date": start_date,
            "end_date": end_date,
            "route": route,
            "total_points": len(route)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
