"""
Predefined expressway routes for vehicle simulation.
Real GPS coordinates for major Indian expressways.
"""

from typing import List, Dict, Tuple
from dataclasses import dataclass


@dataclass
class Waypoint:
    """A point along a route"""
    name: str
    lat: float
    lng: float


@dataclass
class Route:
    """An expressway route with waypoints"""
    name: str
    waypoints: List[Waypoint]
    speed_limit: float  # km/h

    def get_total_distance_km(self) -> float:
        """Calculate approximate total distance (simplified)"""
        # Simplified: just count waypoints * average distance
        # In reality, you'd use Haversine formula
        return len(self.waypoints) * 20  # Rough estimate

    def create_follower(self):
        """Create a RouteFollower for this route"""
        from .movement import RouteFollower
        return RouteFollower(self)


# Delhi-Jaipur Expressway (NH-48, ~270 km)
DELHI_JAIPUR_ROUTE = Route(
    name="Delhi-Jaipur Corridor",
    speed_limit=100.0,
    waypoints=[
        Waypoint("Delhi (Dhaula Kuan)", 28.5945, 77.1622),
        Waypoint("Gurugram", 28.4595, 77.0266),
        Waypoint("Manesar", 28.3629, 76.9318),
        Waypoint("Dharuhera", 28.2053, 76.7944),
        Waypoint("Rewari", 28.1989, 76.6193),
        Waypoint("Shahjahanpur", 27.8833, 76.2667),
        Waypoint("Behror", 27.8881, 76.2814),
        Waypoint("Kotputli", 27.7081, 76.2028),
        Waypoint("Shahpura", 27.3917, 75.9639),
        Waypoint("Jaipur (Ajmer Road)", 26.9124, 75.7873),
    ]
)

# Mumbai-Pune Expressway (NH-48, ~94 km)
MUMBAI_PUNE_ROUTE = Route(
    name="Mumbai-Pune Corridor",
    speed_limit=100.0,
    waypoints=[
        Waypoint("Mumbai (Kalamboli)", 19.0760, 73.1263),
        Waypoint("Panvel", 18.9894, 73.1175),
        Waypoint("Khopoli", 18.7867, 73.3453),
        Waypoint("Lonavala", 18.7537, 73.4086),
        Waypoint("Khandala", 18.7467, 73.3833),
        Waypoint("Talegaon", 18.7351, 73.6765),
        Waypoint("Pune (Hinjewadi)", 18.5204, 73.8567),
    ]
)

# Bangalore-Chennai Expressway (NH-44, ~345 km)
BANGALORE_CHENNAI_ROUTE = Route(
    name="Bangalore-Chennai Corridor",
    speed_limit=100.0,
    waypoints=[
        Waypoint("Bangalore (Electronic City)", 12.8456, 77.6603),
        Waypoint("Hosur", 12.7409, 77.8253),
        Waypoint("Krishnagiri", 12.5186, 78.2137),
        Waypoint("Dharmapuri", 12.1211, 78.1582),
        Waypoint("Salem", 11.6643, 78.1460),
        Waypoint("Vellore", 12.9165, 79.1325),
        Waypoint("Ranipet", 12.9222, 79.3333),
        Waypoint("Kanchipuram", 12.8342, 79.7036),
        Waypoint("Chennai (Tambaram)", 12.9249, 80.1000),
    ]
)

# Hyderabad-Vijayawada Expressway (NH-65, ~275 km)
HYDERABAD_VIJAYAWADA_ROUTE = Route(
    name="Hyderabad-Vijayawada Corridor",
    speed_limit=100.0,
    waypoints=[
        Waypoint("Hyderabad (Shamshabad)", 17.2403, 78.4294),
        Waypoint("Choutuppal", 17.1667, 78.8667),
        Waypoint("Suryapet", 17.1500, 79.6167),
        Waypoint("Kodad", 16.9967, 79.9631),
        Waypoint("Miryalaguda", 16.8772, 79.5661),
        Waypoint("Nalgonda", 17.0500, 79.2667),
        Waypoint("Guntur", 16.3067, 80.4365),
        Waypoint("Vijayawada", 16.5062, 80.6480),
    ]
)


# Fleet to Route mapping
FLEET_ROUTES = {
    "delhi_jaipur": DELHI_JAIPUR_ROUTE,
    "mumbai_pune": MUMBAI_PUNE_ROUTE,
    "bangalore_chennai": BANGALORE_CHENNAI_ROUTE,
    "hyderabad_vijayawada": HYDERABAD_VIJAYAWADA_ROUTE,
}


def get_route_for_fleet(fleet_name: str) -> Route:
    """Get route for a given fleet"""
    return FLEET_ROUTES.get(fleet_name, MUMBAI_PUNE_ROUTE)


def get_fleet_routes() -> Dict:
    """Get fleet configuration with routes and counts"""
    from .config import config

    return {
        "Delhi-Jaipur Corridor": {
            "route": DELHI_JAIPUR_ROUTE,
            "count": config.fleet_delhi_jaipur_count,
            "prefix": "DL-JA"
        },
        "Mumbai-Pune Corridor": {
            "route": MUMBAI_PUNE_ROUTE,
            "count": config.fleet_mumbai_pune_count,
            "prefix": "MH-PN"
        },
        "Bangalore-Chennai Corridor": {
            "route": BANGALORE_CHENNAI_ROUTE,
            "count": config.fleet_bangalore_chennai_count,
            "prefix": "KA-TN"
        },
        "Hyderabad-Vijayawada Corridor": {
            "route": HYDERABAD_VIJAYAWADA_ROUTE,
            "count": config.fleet_hyderabad_vijayawada_count,
            "prefix": "TS-AP"
        }
    }

