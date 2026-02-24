"""
Vehicle Endpoints

Handles vehicle queries, location tracking, telemetry, and statistics.
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from uuid import UUID
from typing import List, Optional

from app.api.deps import (
    get_request_context,
    RequestContext,
    check_permission,
    get_db_connection,
    get_redis_client
)
from app.core.permissions import Permission
from app.domains.fleet.repository import VehicleRepository
from app.domains.telemetry.repository import TelemetryRepository
from app.models.common import PaginationParams as CommonPaginationParams
from app.models.common import DateRangeFilter
from app.api.v1.utils.time_ranges import period_to_window

router = APIRouter()


def _parse_vehicle_uuid(vehicle_id: str) -> Optional[UUID]:
    try:
        return UUID(vehicle_id)
    except Exception:
        return None


# Initialize repositories
async def get_vehicle_repo(
    db=Depends(get_db_connection),
    redis=Depends(get_redis_client)
) -> VehicleRepository:
    """Get vehicle repository."""
    return VehicleRepository(db=db, redis=redis)


async def get_telemetry_repo(
    db=Depends(get_db_connection),
    redis=Depends(get_redis_client)
) -> TelemetryRepository:
    """Get telemetry repository."""
    return TelemetryRepository(db=db, redis=redis)


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def list_vehicles(
    context: RequestContext = Depends(RequestContext),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    vehicle_status: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    include_unregistered: bool = Query(
        True,
        description="Include vehicles present in telemetry even if not in vehicles master table"
    ),
    exclude_demo_seed: bool = Query(
        True,
        description="Exclude default demo seed vehicles from list"
    ),
    repo: VehicleRepository = Depends(get_vehicle_repo)
):
    """
    List all vehicles in user's fleet with pagination and filters.
    
    **Filters:**
    - status: Vehicle status (active, inactive, maintenance)
    - search: Search by vehicle_id or license_plate
    
    **Returns:**
    - items: List of vehicles
    - total: Total number of vehicles
    - page: Current page
    - limit: Items per page
    """
    try:
        pagination = CommonPaginationParams(page=page, limit=limit)
        result = await repo.list_vehicles_with_live_data(
            fleet_id=context.tenant_id,
            pagination=pagination,
            status=vehicle_status,
            search=search,
            include_unregistered=include_unregistered,
            exclude_demo_seed=exclude_demo_seed,
        )

        return {
            "items": result.items,
            "total": result.total,
            "page": result.page,
            "limit": result.limit,
            "pages": result.total_pages,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list vehicles: {str(e)}"
        )


@router.get(
    "/{vehicle_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_vehicle(
    vehicle_id: str,
    context: RequestContext = Depends(RequestContext),
    repo: VehicleRepository = Depends(get_vehicle_repo)
):
    """
    Get detailed information about a specific vehicle.
    
    **Returns:**
    - vehicle_id: Vehicle identifier
    - fleet_id: Fleet the vehicle belongs to
    - status: Current status
    - make: Vehicle make
    - model: Vehicle model
    - license_plate: License plate
    - location: Current location
    - current_state: Current telemetry state (fuel, temp, speed)
    """
    try:
        vehicle_uuid = _parse_vehicle_uuid(vehicle_id)
        if vehicle_uuid is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Vehicle {vehicle_id} not found"
            )

        vehicle = await repo.get_vehicle_detail(vehicle_uuid, context.tenant_id)
        
        if not vehicle:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Vehicle {vehicle_id} not found"
            )
        
        return vehicle
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get vehicle: {str(e)}"
        )


@router.get(
    "/{vehicle_id}/location/latest",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_vehicle_location(
    vehicle_id: str,
    context: RequestContext = Depends(RequestContext),
    repo: TelemetryRepository = Depends(get_telemetry_repo)
):
    """
    Get current location of a vehicle.
    
    **Returns:**
    - vehicle_id: Vehicle identifier
    - latitude: Current latitude
    - longitude: Current longitude
    - accuracy_meters: GPS accuracy
    - timestamp: Location timestamp
    - speed_kmh: Current speed
    - heading: Direction (0-360 degrees)
    """
    try:
        vehicle_uuid = _parse_vehicle_uuid(vehicle_id)
        if vehicle_uuid is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No location data for vehicle {vehicle_id}"
            )

        location = await repo.get_latest_telemetry(vehicle_uuid, context.tenant_id)
        
        if not location:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No location data for vehicle {vehicle_id}"
            )
        
        return {
            "vehicle_id": vehicle_id,
            "latitude": location.latitude,
            "longitude": location.longitude,
            "accuracy_meters": None,
            "timestamp": location.timestamp,
            "speed_kmh": location.speed_kmh,
            "heading": None,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get location: {str(e)}"
        )


@router.get(
    "/{vehicle_id}/location/history",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_vehicle_location_history(
    vehicle_id: str,
    start_date: str = Query(...),
    end_date: str = Query(...),
    context: RequestContext = Depends(RequestContext),
    repo: TelemetryRepository = Depends(get_telemetry_repo)
):
    """
    Get location history for a vehicle over a date range.
    
    **Query Parameters:**
    - start_date: Start date (ISO format)
    - end_date: End date (ISO format)
    
    **Returns:**
    - locations: List of location points with timestamps
    - total: Total number of points
    """
    try:
        vehicle_uuid = _parse_vehicle_uuid(vehicle_id)
        if vehicle_uuid is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No location data for vehicle {vehicle_id}"
            )
        date_range = DateRangeFilter(
            start_date=start_date,
            end_date=end_date,
        )

        locations = await repo.get_vehicle_location_history(
            vehicle_id=vehicle_uuid,
            fleet_id=context.tenant_id,
            date_range=date_range,
        )
        
        return {
            "vehicle_id": vehicle_id,
            "locations": locations,
            "total": len(locations),
            "start_date": start_date,
            "end_date": end_date
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get location history: {str(e)}"
        )


@router.get(
    "/{vehicle_id}/telemetry",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_vehicle_telemetry(
    vehicle_id: str,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    interval: str = Query("1h"),
    context: RequestContext = Depends(RequestContext),
    repo: TelemetryRepository = Depends(get_telemetry_repo)
):
    """
    Get telemetry data for a vehicle.
    
    **Query Parameters:**
    - start_date: Start date (optional)
    - end_date: End date (optional)
    - interval: Aggregation interval (1h, 1d, default=1h)
    
    **Returns:**
    - telemetry: List of telemetry points with timestamps
    """
    try:
        vehicle_uuid = _parse_vehicle_uuid(vehicle_id)
        if vehicle_uuid is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No telemetry data for vehicle {vehicle_id}"
            )
        date_range = DateRangeFilter(
            start_date=start_date,
            end_date=end_date,
        )

        telemetry = await repo.get_telemetry_aggregates(
            vehicle_id=vehicle_uuid,
            fleet_id=context.tenant_id,
            date_range=date_range,
            interval=interval
        )
        
        return {
            "vehicle_id": vehicle_id,
            "telemetry": telemetry,
            "total": len(telemetry),
            "interval": interval
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get telemetry: {str(e)}"
        )


@router.get(
    "/{vehicle_id}/statistics",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_vehicle_statistics(
    vehicle_id: str,
    period: str = Query("day"),
    context: RequestContext = Depends(RequestContext),
    db=Depends(get_db_connection),
):
    """
    Get vehicle statistics for a period.
    
    **Query Parameters:**
    - period: Time period (hour, day, week, month)
    
    **Returns:**
    - distance_km: Total distance traveled
    - avg_speed_kmh: Average speed
    - max_speed_kmh: Maximum speed
    - fuel_consumed: Fuel consumed
    - active_hours: Hours vehicle was active
    """
    vehicle_uuid = _parse_vehicle_uuid(vehicle_id)
    if vehicle_uuid is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle {vehicle_id} not found",
        )

    normalized_period, start_time, end_time = period_to_window(period)
    metrics = await db.fetchrow(
        """
        SELECT
            GREATEST(MAX(odometer_km) - MIN(odometer_km), 0) AS distance_km,
            COALESCE(AVG(speed_kmh), 0) AS avg_speed_kmh,
            COALESCE(MAX(speed_kmh), 0) AS max_speed_kmh,
            GREATEST(MAX(fuel_pct) - MIN(fuel_pct), 0) AS fuel_consumed_pct,
            COALESCE(COUNT(*) FILTER (WHERE engine_on), 0) * (5.0 / 3600.0) AS active_hours
        FROM vehicle_telemetry
        WHERE vehicle_id = $1 AND fleet_id = $2 AND timestamp BETWEEN $3 AND $4
        """,
        vehicle_uuid,
        context.tenant_id,
        start_time,
        end_time,
    )
    if not metrics:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No telemetry data for vehicle {vehicle_id}",
        )

    return {
        "vehicle_id": vehicle_id,
        "period": normalized_period,
        "distance_km": round(float(metrics["distance_km"] or 0), 2),
        "avg_speed_kmh": round(float(metrics["avg_speed_kmh"] or 0), 2),
        "max_speed_kmh": round(float(metrics["max_speed_kmh"] or 0), 2),
        "fuel_consumed": round(float(metrics["fuel_consumed_pct"] or 0), 2),
        "active_hours": round(float(metrics["active_hours"] or 0), 2),
    }
