"""Dispatch Endpoints"""
from fastapi import APIRouter, HTTPException, status, Depends
from uuid import UUID

from app.api.deps import (
    get_request_context,
    RequestContext,
    check_permission,
    get_db_connection,
    get_redis_client,
)
from app.core.permissions import Permission
from app.domains.dispatch.repository import DispatchRepository

router = APIRouter()


async def get_dispatch_repo(
    db=Depends(get_db_connection),
    redis=Depends(get_redis_client),
) -> DispatchRepository:
    return DispatchRepository(db=db, redis=redis)


@router.post(
    "/find-available-vehicles",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def find_available_vehicles(
    request: dict,
    context: RequestContext = Depends(RequestContext),
    repo: DispatchRepository = Depends(get_dispatch_repo)
):
    """Find available vehicles for a delivery."""
    try:
        delivery_location = request.get("delivery_location")
        latitude = (delivery_location or {}).get("lat")
        longitude = (delivery_location or {}).get("lng")
        if latitude is None or longitude is None:
            raise HTTPException(status_code=422, detail="delivery_location lat/lng required")

        vehicles = await repo.find_available_vehicles(
            latitude=float(latitude),
            longitude=float(longitude),
            fleet_id=context.tenant_id,
        )
        
        return {
            "available_vehicles": vehicles,
            "total": len(vehicles),
            "delivery_location": delivery_location
        }
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/assign-vehicle",
    dependencies=[Depends(check_permission(Permission.VEHICLES_WRITE))]
)
async def assign_vehicle(
    request: dict,
    context: RequestContext = Depends(RequestContext),
    repo: DispatchRepository = Depends(get_dispatch_repo)
):
    """Assign a vehicle to a delivery."""
    try:
        vehicle_id_raw = request.get("vehicle_id")
        delivery_location = request.get("delivery_location")
        vehicle_id = UUID(str(vehicle_id_raw))
        assignment = await repo.assign_vehicle(
            vehicle_id=vehicle_id,
            delivery_id=str(request.get("delivery_id", "test-delivery")),
            pickup_lat=float((delivery_location or {}).get("lat", 0)),
            pickup_lon=float((delivery_location or {}).get("lng", 0)),
            delivery_lat=float((delivery_location or {}).get("lat", 0)),
            delivery_lon=float((delivery_location or {}).get("lng", 0)),
        )
        
        return {
            "success": True,
            "assignment": assignment,
            "message": f"Vehicle {vehicle_id_raw} assigned"
        }
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/assignments",
    dependencies=[Depends(check_permission(Permission.VEHICLES_READ))]
)
async def get_assignments(
    context: RequestContext = Depends(RequestContext),
    repo: DispatchRepository = Depends(get_dispatch_repo)
):
    """Get all active assignments."""
    try:
        assignments = await repo.get_active_assignments(context.tenant_id)
        return {
            "items": assignments,
            "total": len(assignments)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
