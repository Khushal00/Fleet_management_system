"""
GraphQL query resolvers.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID
import strawberry

from app.config import settings
from app.core.database import get_db_pool
from app.domains.fleet.repository import VehicleRepository, FleetRepository
from app.domains.monitoring.repository import AlertRepository
from app.graphql.types import HealthStatus, VehicleNode, FleetNode, AlertNode
from app.models.common import PaginationParams


def _context_user(info) -> dict:
    user = info.context.get("user")
    if not user:
        raise ValueError("Authentication required for this query")
    return user


@strawberry.type
class Query:
    @strawberry.field
    def ping(self) -> str:
        return "pong"

    @strawberry.field
    def server_time(self) -> str:
        return datetime.utcnow().isoformat() + "Z"

    @strawberry.field
    def health(self) -> HealthStatus:
        return HealthStatus(
            status="healthy",
            service=settings.service_name,
            version=settings.service_version,
        )

    @strawberry.field
    async def vehicle(self, info, id: str) -> Optional[VehicleNode]:
        user = _context_user(info)
        try:
            vehicle_id = UUID(id)
            tenant_id = UUID(user["tenant_id"])
        except Exception:
            return None

        pool = await get_db_pool()
        async with pool.acquire() as conn:
            repo = VehicleRepository(conn)
            vehicle = await repo.get_vehicle(vehicle_id, tenant_id)
        if not vehicle:
            return None

        return VehicleNode(
            vehicle_id=str(vehicle.vehicle_id),
            fleet_id=str(vehicle.fleet_id),
            status=vehicle.status,
            registration_number=vehicle.registration_number,
            make=vehicle.make,
            model=vehicle.model,
        )

    @strawberry.field
    async def vehicles(
        self,
        info,
        fleet_id: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> List[VehicleNode]:
        user = _context_user(info)
        user_tenant = UUID(user["tenant_id"])
        role = user.get("role")

        target_fleet = user_tenant
        if fleet_id:
            requested = UUID(fleet_id)
            if role != "super_admin" and requested != user_tenant:
                raise ValueError("Cannot query vehicles from another tenant")
            target_fleet = requested

        pool = await get_db_pool()
        async with pool.acquire() as conn:
            repo = VehicleRepository(conn)
            result = await repo.list_vehicles(
                target_fleet,
                PaginationParams(page=max(1, page), limit=max(1, min(limit, 100))),
            )

        return [
            VehicleNode(
                vehicle_id=str(v["vehicle_id"]),
                fleet_id=str(v["fleet_id"]),
                status=v.get("status"),
                registration_number=v.get("registration_number"),
                make=v.get("make"),
                model=v.get("model"),
            )
            for v in result.items
        ]

    @strawberry.field
    async def fleet(self, info, id: str) -> Optional[FleetNode]:
        user = _context_user(info)
        role = user.get("role")
        user_tenant = UUID(user["tenant_id"])
        requested = UUID(id)
        if role != "super_admin" and requested != user_tenant:
            raise ValueError("Cannot query another tenant fleet")

        pool = await get_db_pool()
        async with pool.acquire() as conn:
            repo = FleetRepository(conn)
            fleet = await repo.get_fleet(requested)
        if not fleet:
            return None

        return FleetNode(
            fleet_id=str(fleet.fleet_id),
            fleet_name=fleet.fleet_name,
            company_name=fleet.company_name,
            contact_email=fleet.contact_email,
            contact_phone=fleet.contact_phone,
            is_active=fleet.is_active,
        )

    @strawberry.field
    async def alerts(
        self,
        info,
        fleet_id: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> List[AlertNode]:
        user = _context_user(info)
        role = user.get("role")
        user_tenant = UUID(user["tenant_id"])
        target_fleet = user_tenant
        if fleet_id:
            requested = UUID(fleet_id)
            if role != "super_admin" and requested != user_tenant:
                raise ValueError("Cannot query another tenant alerts")
            target_fleet = requested

        acknowledged = False if status == "active" else None

        pool = await get_db_pool()
        async with pool.acquire() as conn:
            repo = AlertRepository(conn)
            result = await repo.get_alerts(
                fleet_id=target_fleet,
                acknowledged=acknowledged,
                pagination=PaginationParams(page=max(1, page), limit=max(1, min(limit, 100))),
            )

        return [
            AlertNode(
                id=int(a["id"]),
                vehicle_id=str(a["vehicle_id"]),
                fleet_id=str(a["fleet_id"]),
                alert_type=a.get("alert_type"),
                severity=a.get("severity"),
                message=a.get("message"),
                resolved=bool(a.get("resolved", False)),
            )
            for a in result.items
        ]
