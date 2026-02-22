"""
GraphQL types for the serving layer.
"""
from typing import Optional

import strawberry


@strawberry.type
class ServiceStatus:
    name: str
    status: str


@strawberry.type
class HealthStatus:
    status: str
    service: str
    version: str


@strawberry.type
class VehicleNode:
    vehicle_id: str
    fleet_id: str
    status: Optional[str] = None
    registration_number: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None


@strawberry.type
class FleetNode:
    fleet_id: str
    fleet_name: str
    company_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    is_active: bool = True


@strawberry.type
class AlertNode:
    id: int
    vehicle_id: str
    fleet_id: str
    alert_type: Optional[str] = None
    severity: Optional[str] = None
    message: Optional[str] = None
    resolved: bool = False

