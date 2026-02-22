"""
Vehicle movement logic - GPS interpolation along routes.
"""

import math
import random
from typing import Tuple
from .routes import Route, Waypoint


def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate distance between two GPS coordinates in kilometers.
    Uses Haversine formula.
    """
    R = 6371  # Earth's radius in kilometers
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)
    
    a = (math.sin(delta_lat / 2) ** 2 +
         math.cos(lat1_rad) * math.cos(lat2_rad) *
         math.sin(delta_lng / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


def interpolate_position(
    start: Waypoint,
    end: Waypoint,
    progress: float
) -> Tuple[float, float]:
    """
    Interpolate GPS position between two waypoints.
    
    Args:
        start: Starting waypoint
        end: Ending waypoint
        progress: Progress between 0.0 (start) and 1.0 (end)
    
    Returns:
        Tuple of (lat, lng)
    """
    progress = max(0.0, min(1.0, progress))  # Clamp to [0, 1]
    
    lat = start.lat + (end.lat - start.lat) * progress
    lng = start.lng + (end.lng - start.lng) * progress
    
    return lat, lng


def calculate_bearing(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate bearing (direction) from point 1 to point 2 in degrees.
    """
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lng = math.radians(lng2 - lng1)
    
    x = math.sin(delta_lng) * math.cos(lat2_rad)
    y = (math.cos(lat1_rad) * math.sin(lat2_rad) -
         math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(delta_lng))
    
    bearing = math.atan2(x, y)
    bearing_degrees = math.degrees(bearing)
    
    return (bearing_degrees + 360) % 360


class VehicleMovement:
    """Manages vehicle movement along a route"""
    
    def __init__(self, route: Route, is_reverse: bool = False):
        self.route = route
        self.is_reverse = is_reverse
        self.waypoints = list(reversed(route.waypoints)) if is_reverse else route.waypoints
        
        # Current position state
        self.current_waypoint_index = 0
        self.progress_to_next = 0.0  # 0.0 to 1.0
        
        # Movement state
        self.is_stationary = False
        self.stationary_duration = 0  # seconds
        
    def get_current_position(self) -> Tuple[float, float]:
        """Get current GPS coordinates"""
        if self.current_waypoint_index >= len(self.waypoints) - 1:
            # At last waypoint
            last = self.waypoints[-1]
            return last.lat, last.lng
        
        start = self.waypoints[self.current_waypoint_index]
        end = self.waypoints[self.current_waypoint_index + 1]
        
        return interpolate_position(start, end, self.progress_to_next)
    
    def update_position(self, speed_kmh: float, time_delta_seconds: float):
        """
        Update vehicle position based on speed and time elapsed.
        
        Args:
            speed_kmh: Current speed in km/h
            time_delta_seconds: Time elapsed since last update
        """
        if self.is_stationary or speed_kmh == 0:
            self.stationary_duration += time_delta_seconds
            return
        
        self.stationary_duration = 0
        
        # Calculate distance traveled
        distance_km = (speed_kmh * time_delta_seconds) / 3600  # Convert to km
        
        # Get current segment
        if self.current_waypoint_index >= len(self.waypoints) - 1:
            # Reached end, reverse direction
            self.waypoints = list(reversed(self.waypoints))
            self.current_waypoint_index = 0
            self.progress_to_next = 0.0
            return
        
        start = self.waypoints[self.current_waypoint_index]
        end = self.waypoints[self.current_waypoint_index + 1]
        
        # Calculate segment distance
        segment_distance = haversine_distance(start.lat, start.lng, end.lat, end.lng)
        
        if segment_distance == 0:
            # Waypoints are same, move to next
            self.current_waypoint_index += 1
            self.progress_to_next = 0.0
            return
        
        # Update progress
        progress_increment = distance_km / segment_distance
        self.progress_to_next += progress_increment
        
        # Check if reached next waypoint
        while self.progress_to_next >= 1.0:
            self.progress_to_next -= 1.0
            self.current_waypoint_index += 1
            
            if self.current_waypoint_index >= len(self.waypoints) - 1:
                # Reached end
                self.current_waypoint_index = len(self.waypoints) - 1
                self.progress_to_next = 0.0
                break
            
            # Recalculate for next segment
            start = self.waypoints[self.current_waypoint_index]
            end = self.waypoints[self.current_waypoint_index + 1]
            segment_distance = haversine_distance(start.lat, start.lng, end.lat, end.lng)
            
            if segment_distance == 0:
                continue


class RouteFollower:
    """Simplified route follower for vehicle movement"""

    def __init__(self, route: Route):
        self.movement = VehicleMovement(route, is_reverse=random.choice([True, False]))
        self.route = route

    @property
    def current_position(self) -> Tuple[float, float]:
        """Get current GPS position"""
        return self.movement.get_current_position()

    def get_next_position(self, time_delta_seconds: float) -> Tuple[Tuple[float, float], float]:
        """
        Get next position and speed after time delta.

        Returns:
            ((lat, lng), speed_kmh)
        """
        from .config import config

        # Generate realistic speed
        speed_kmh = random.uniform(config.vehicle_min_speed, config.vehicle_max_speed)

        # Update position
        self.movement.update_position(speed_kmh, time_delta_seconds)

        # Get new position
        new_position = self.movement.get_current_position()

        return new_position, speed_kmh

