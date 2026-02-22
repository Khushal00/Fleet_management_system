# Bounded Contexts - Detailed Explanation with Examples

## 🎯 Goal

Explain each bounded context in **business terms** with **real-world examples** so you understand:
- What each context is responsible for
- How they interact with each other
- Why separation matters

---

## 📦 **REAL-WORLD SCENARIO**

Let's use a **real delivery scenario** to explain all contexts:

### **The Story:**

> **Acme Logistics** runs a fleet of 100 delivery trucks in Delhi.
> 
> **Today's scenario:**
> - Driver "Rajesh" needs to deliver 500kg of perishable goods
> - Pickup: Connaught Place (28.6315°N, 77.2167°E)
> - Delivery: Gurgaon (28.4595°N, 77.0266°E)
> - Time: 2:00 PM, urgent delivery

Let's see how each bounded context handles this...

---

## 1️⃣ **FLEET MANAGEMENT CONTEXT** 🚗

### **Business Responsibility:**
"Manage the company's vehicle assets and fleet information"

### **What it knows:**
- Which vehicles exist
- Vehicle specifications (capacity, type, license plate)
- Vehicle ownership (which fleet owns which vehicle)
- Vehicle metadata (refrigeration, max capacity)

### **What it does NOT know:**
- ❌ Where vehicles are right now (that's Telemetry)
- ❌ Who's driving them (that's Dispatch)
- ❌ If they have alerts (that's Monitoring)

### **Example Operations:**

```python
# Fleet Management Context

class FleetManagementService:
    """Manages fleet and vehicle assets"""
    
    async def register_new_vehicle(
        self,
        fleet_id: UUID,
        license_plate: str,
        vehicle_type: str,
        max_capacity_kg: float,
        has_refrigeration: bool
    ) -> Vehicle:
        """
        Business Rule: Register a new vehicle in the fleet
        
        Example:
        - Fleet Manager adds new truck "DL-01-AB-1234"
        - Type: Refrigerated Truck
        - Capacity: 1000kg
        """
        vehicle = Vehicle(
            fleet_id=fleet_id,
            license_plate=license_plate,
            vehicle_type=vehicle_type,
            max_capacity_kg=max_capacity_kg,
            has_refrigeration=has_refrigeration,
            status="available"
        )
        
        await self.repository.create(vehicle)
        
        # Publish event for other contexts
        await event_bus.publish(VehicleRegisteredEvent(
            vehicle_id=vehicle.vehicle_id,
            fleet_id=fleet_id,
            vehicle_type=vehicle_type
        ))
        
        return vehicle
    
    async def get_vehicle_specifications(
        self,
        vehicle_id: UUID
    ) -> VehicleSpecs:
        """
        Get vehicle specifications
        
        Example:
        - Dispatch asks: "What's the capacity of truck DL-01-AB-1234?"
        - Fleet responds: "1000kg, refrigerated"
        """
        vehicle = await self.repository.get_by_id(vehicle_id)
        
        return VehicleSpecs(
            vehicle_id=vehicle.vehicle_id,
            max_capacity_kg=vehicle.max_capacity_kg,
            has_refrigeration=vehicle.has_refrigeration,
            vehicle_type=vehicle.vehicle_type
        )
    
    async def mark_vehicle_under_maintenance(
        self,
        vehicle_id: UUID
    ):
        """
        Business Rule: Take vehicle offline for maintenance
        
        Example:
        - Fleet Manager: "Truck DL-01-AB-1234 needs service"
        - Status changes to "maintenance"
        - Dispatch is notified (via event) to not assign this vehicle
        """
        await self.repository.update_status(vehicle_id, "maintenance")
        
        await event_bus.publish(VehicleStatusChangedEvent(
            vehicle_id=vehicle_id,
            old_status="available",
            new_status="maintenance"
        ))
```

### **Real-World Example:**

**Scenario:** Fleet Manager adds a new refrigerated truck

```
Fleet Manager → Fleet Context
    ↓
Fleet Context creates vehicle record
    ↓
Fleet Context publishes "VehicleRegistered" event
    ↓
    ├─→ Monitoring Context: Start monitoring this vehicle
    ├─→ Analytics Context: Include in fleet statistics
    └─→ Dispatch Context: Vehicle available for assignments
```

---

## 2️⃣ **DISPATCH CONTEXT** 📦

### **Business Responsibility:**
"Match drivers with vehicles and manage delivery assignments"

### **What it knows:**
- Which drivers are available
- Driver skills and ratings
- Current assignments
- Assignment status (pending, in-progress, completed)

### **What it does NOT know:**
- ❌ Vehicle specifications (asks Fleet Context)
- ❌ Current vehicle location (asks Telemetry Context)
- ❌ If vehicle has alerts (asks Monitoring Context)

### **Example Operations:**

```python
# Dispatch Context

class DispatchService:
    """Manages driver assignments and deliveries"""
    
    def __init__(
        self,
        fleet_service: FleetManagementService,  # Dependency on Fleet Context
        telemetry_service: TelemetryService,    # Dependency on Telemetry Context
        monitoring_service: MonitoringService   # Dependency on Monitoring Context
    ):
        self.fleet_service = fleet_service
        self.telemetry_service = telemetry_service
        self.monitoring_service = monitoring_service
    
    async def find_best_vehicle_for_delivery(
        self,
        pickup_location: Location,
        required_capacity_kg: float,
        item_type: str,  # "perishable" or "regular"
        urgency: str     # "urgent" or "normal"
    ) -> List[VehicleMatch]:
        """
        Business Rule: Find the best vehicle for a delivery
        
        Example:
        - Dispatcher: "Need to deliver 500kg perishable goods from CP to Gurgaon"
        - System finds: Refrigerated trucks with 500kg+ capacity, nearby, no alerts
        """
        
        # Step 1: Ask Fleet Context for suitable vehicles
        vehicles = await self.fleet_service.get_vehicles_by_criteria(
            min_capacity_kg=required_capacity_kg,
            has_refrigeration=(item_type == "perishable"),
            status="available"
        )
        # Fleet Context returns: [Truck-A, Truck-B, Truck-C]
        
        # Step 2: Ask Telemetry Context for current locations
        vehicle_locations = await self.telemetry_service.get_latest_locations(
            vehicle_ids=[v.vehicle_id for v in vehicles]
        )
        # Telemetry Context returns: 
        # Truck-A: 2km away
        # Truck-B: 5km away
        # Truck-C: 10km away
        
        # Step 3: Ask Monitoring Context if any have critical alerts
        vehicle_alerts = await self.monitoring_service.get_active_alerts(
            vehicle_ids=[v.vehicle_id for v in vehicles]
        )
        # Monitoring Context returns:
        # Truck-A: No alerts
        # Truck-B: LOW_FUEL alert
        # Truck-C: No alerts
        
        # Step 4: Rank vehicles (Dispatch's business logic)
        ranked_vehicles = self._rank_vehicles(
            vehicles=vehicles,
            locations=vehicle_locations,
            alerts=vehicle_alerts,
            pickup_location=pickup_location,
            urgency=urgency
        )
        
        # Result: Truck-A (closest, no alerts, suitable)
        return ranked_vehicles
    
    async def create_assignment(
        self,
        driver_id: UUID,
        vehicle_id: UUID,
        pickup_location: Location,
        delivery_location: Location,
        item_type: str,
        item_weight_kg: float
    ) -> Assignment:
        """
        Business Rule: Assign driver to vehicle for delivery
        
        Example:
        - Dispatcher: "Assign Rajesh to Truck-A for this delivery"
        """
        
        # Business Rule: Check if driver is available
        driver = await self.repository.get_driver(driver_id)
        if driver.status != "on_duty":
            raise BusinessRuleViolation("Driver is not on duty")
        
        # Business Rule: Check if vehicle is available
        # (Ask Fleet Context)
        vehicle = await self.fleet_service.get_vehicle(vehicle_id)
        if vehicle.status != "available":
            raise BusinessRuleViolation("Vehicle is not available")
        
        # Create assignment
        assignment = Assignment(
            driver_id=driver_id,
            vehicle_id=vehicle_id,
            pickup_location=pickup_location,
            delivery_location=delivery_location,
            item_type=item_type,
            item_weight_kg=item_weight_kg,
            status="pending",
            assigned_at=datetime.now()
        )
        
        await self.repository.create(assignment)
        
        # Publish event
        await event_bus.publish(AssignmentCreatedEvent(
            assignment_id=assignment.assignment_id,
            driver_id=driver_id,
            vehicle_id=vehicle_id,
            pickup_location=pickup_location,
            delivery_location=delivery_location
        ))
        
        return assignment
    
    async def complete_assignment(
        self,
        assignment_id: UUID
    ):
        """
        Business Rule: Mark assignment as completed
        
        Example:
        - Driver Rajesh: "Delivery completed"
        """
        assignment = await self.repository.get_assignment(assignment_id)
        assignment.status = "completed"
        assignment.completed_at = datetime.now()
        
        await self.repository.update(assignment)
        
        # Publish event
        await event_bus.publish(AssignmentCompletedEvent(
            assignment_id=assignment_id,
            driver_id=assignment.driver_id,
            vehicle_id=assignment.vehicle_id,
            completed_at=assignment.completed_at
        ))
```

### **Real-World Example:**

**Scenario:** Dispatcher creates a delivery assignment

```
Dispatcher → Dispatch Context: "Find vehicle for 500kg perishable delivery"
    ↓
Dispatch Context → Fleet Context: "Give me refrigerated trucks with 500kg+ capacity"
    ↓
Fleet Context → Dispatch Context: [Truck-A, Truck-B, Truck-C]
    ↓
Dispatch Context → Telemetry Context: "Where are these trucks now?"
    ↓
Telemetry Context → Dispatch Context: Truck-A is 2km away
    ↓
Dispatch Context → Monitoring Context: "Any alerts on these trucks?"
    ↓
Monitoring Context → Dispatch Context: Truck-B has LOW_FUEL alert
    ↓
Dispatch Context: Ranks vehicles, selects Truck-A
    ↓
Dispatch Context: Creates assignment (Rajesh + Truck-A)
    ↓
Dispatch Context → Event Bus: "AssignmentCreated" event
    ↓
    ├─→ Fleet Context: Mark Truck-A as "assigned"
    ├─→ Monitoring Context: Start monitoring this assignment
    └─→ Analytics Context: Update assignment statistics
```

---

## 3️⃣ **TELEMETRY CONTEXT** 📡

### **Business Responsibility:**
"Collect, store, and provide access to real-time vehicle sensor data"

### **What it knows:**
- Current vehicle location (GPS coordinates)
- Vehicle speed, fuel level, engine temperature
- Sensor readings over time (time-series data)
- Latest state of each vehicle

### **What it does NOT know:**
- ❌ Vehicle specifications (that's Fleet Context)
- ❌ Who's driving (that's Dispatch Context)
- ❌ If readings are abnormal (that's Monitoring Context)

### **Example Operations:**

```python
# Telemetry Context

class TelemetryService:
    """Manages vehicle telemetry data"""

    async def ingest_telemetry(
        self,
        vehicle_id: UUID,
        location: Location,
        speed_kmh: float,
        fuel_pct: float,
        engine_temp_c: float,
        timestamp: datetime
    ):
        """
        Business Rule: Store telemetry reading

        Example:
        - Truck-A sends: Location (28.6315°N, 77.2167°E), Speed 60km/h, Fuel 45%
        - System stores in TimescaleDB
        - Updates Redis cache with latest state
        """

        # Store in TimescaleDB (time-series database)
        await self.repository.insert_telemetry(
            vehicle_id=vehicle_id,
            location=location,
            speed_kmh=speed_kmh,
            fuel_pct=fuel_pct,
            engine_temp_c=engine_temp_c,
            timestamp=timestamp
        )

        # Update Redis cache (latest state)
        await self.cache.set_vehicle_state(
            vehicle_id=vehicle_id,
            state={
                "location": location,
                "speed_kmh": speed_kmh,
                "fuel_pct": fuel_pct,
                "engine_temp_c": engine_temp_c,
                "last_updated": timestamp
            },
            ttl=30  # 30 seconds
        )

        # Publish event for other contexts
        await event_bus.publish(TelemetryReceivedEvent(
            vehicle_id=vehicle_id,
            location=location,
            speed_kmh=speed_kmh,
            fuel_pct=fuel_pct,
            engine_temp_c=engine_temp_c,
            timestamp=timestamp
        ))

    async def get_latest_location(
        self,
        vehicle_id: UUID
    ) -> Location:
        """
        Get current vehicle location

        Example:
        - Dispatch asks: "Where is Truck-A right now?"
        - Telemetry responds: "28.6315°N, 77.2167°E (2 minutes ago)"
        """

        # Try Redis cache first (fast)
        state = await self.cache.get_vehicle_state(vehicle_id)
        if state:
            return state["location"]

        # Fall back to database
        latest = await self.repository.get_latest_telemetry(vehicle_id)
        return latest.location

    async def get_vehicle_route(
        self,
        vehicle_id: UUID,
        start_time: datetime,
        end_time: datetime
    ) -> List[LocationPoint]:
        """
        Get vehicle route over time

        Example:
        - Analytics asks: "Show me Truck-A's route from 2pm to 4pm"
        - Telemetry responds: [List of GPS points with timestamps]
        """

        return await self.repository.get_telemetry_range(
            vehicle_id=vehicle_id,
            start_time=start_time,
            end_time=end_time
        )
```

### **Real-World Example:**

**Scenario:** Truck-A sends telemetry every 30 seconds during delivery

```
Truck-A GPS Device → Telemetry Context:
    Location: 28.6315°N, 77.2167°E
    Speed: 60 km/h
    Fuel: 45%
    Engine Temp: 85°C
    ↓
Telemetry Context: Stores in TimescaleDB
    ↓
Telemetry Context: Updates Redis cache
    ↓
Telemetry Context → Event Bus: "TelemetryReceived" event
    ↓
    ├→ Monitoring Context: Checks if fuel < 10% (NO, it's 45%)
    ├→ Monitoring Context: Checks if engine temp > 100°C (NO, it's 85°C)
    ├→ Analytics Context: Updates real-time dashboard
    └→ Geospatial Context: Updates vehicle position on map
```

---

## 4️⃣ **MONITORING CONTEXT** 🚨

### **Business Responsibility:**
"Monitor vehicle health and generate alerts when thresholds are violated"

### **What it knows:**
- Alert rules and thresholds
- Active alerts
- Alert history
- Alert acknowledgments

### **What it does NOT know:**
- ❌ Current telemetry values (subscribes to Telemetry events)
- ❌ Vehicle specifications (asks Fleet Context if needed)
- ❌ Who to notify (asks Identity Context)

### **Example Operations:**

```python
# Monitoring Context

class MonitoringService:
    """Monitors vehicle health and generates alerts"""

    async def on_telemetry_received(
        self,
        event: TelemetryReceivedEvent
    ):
        """
        Business Rule: Check telemetry against thresholds

        Example:
        - Telemetry event: Truck-A fuel = 8%
        - Monitoring checks: Is 8% < 10% threshold? YES
        - Monitoring creates: LOW_FUEL alert
        """

        # Check fuel level
        if event.fuel_pct < 10:
            await self.create_alert(
                vehicle_id=event.vehicle_id,
                alert_type="low_fuel",
                severity="high",
                message=f"Fuel level critically low: {event.fuel_pct}%",
                metadata={
                    "fuel_pct": event.fuel_pct,
                    "location": event.location
                }
            )

        # Check engine temperature
        if event.engine_temp_c > 100:
            await self.create_alert(
                vehicle_id=event.vehicle_id,
                alert_type="engine_overheat",
                severity="critical",
                message=f"Engine overheating: {event.engine_temp_c}°C",
                metadata={
                    "engine_temp_c": event.engine_temp_c,
                    "location": event.location
                }
            )

    async def create_alert(
        self,
        vehicle_id: UUID,
        alert_type: str,
        severity: str,
        message: str,
        metadata: dict
    ) -> Alert:
        """
        Business Rule: Create and publish alert

        Example:
        - System detects: Truck-A fuel = 8%
        - Creates alert: LOW_FUEL, severity HIGH
        - Notifies: Fleet Manager, Dispatcher, Driver
        """

        alert = Alert(
            vehicle_id=vehicle_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            metadata=metadata,
            status="active",
            created_at=datetime.now()
        )

        await self.repository.create(alert)

        # Publish event
        await event_bus.publish(AlertCreatedEvent(
            alert_id=alert.alert_id,
            vehicle_id=vehicle_id,
            alert_type=alert_type,
            severity=severity,
            message=message
        ))

        return alert

    async def acknowledge_alert(
        self,
        alert_id: UUID,
        acknowledged_by: UUID,
        notes: str
    ):
        """
        Business Rule: Acknowledge alert

        Example:
        - Dispatcher: "I see the LOW_FUEL alert, driver is heading to gas station"
        """

        alert = await self.repository.get_alert(alert_id)
        alert.status = "acknowledged"
        alert.acknowledged_by = acknowledged_by
        alert.acknowledged_at = datetime.now()
        alert.notes = notes

        await self.repository.update(alert)

        await event_bus.publish(AlertAcknowledgedEvent(
            alert_id=alert_id,
            acknowledged_by=acknowledged_by
        ))

    async def get_active_alerts(
        self,
        vehicle_ids: List[UUID]
    ) -> Dict[UUID, List[Alert]]:
        """
        Get active alerts for vehicles

        Example:
        - Dispatch asks: "Any alerts on Truck-A, Truck-B, Truck-C?"
        - Monitoring responds: "Truck-B has LOW_FUEL alert"
        """

        return await self.repository.get_active_alerts_by_vehicles(vehicle_ids)
```

### **Real-World Example:**

**Scenario:** Truck-A fuel drops below 10% during delivery

```
Telemetry Context → Event Bus: "TelemetryReceived" event (fuel = 8%)
    ↓
Monitoring Context: Receives event
    ↓
Monitoring Context: Checks threshold (8% < 10%? YES)
    ↓
Monitoring Context: Creates LOW_FUEL alert
    ↓
Monitoring Context → Event Bus: "AlertCreated" event
    ↓
    ├→ Dispatch Context: Flags vehicle as needing fuel
    ├→ Analytics Context: Updates alert statistics
    └→ Identity Context: Sends notifications to:
        - Fleet Manager (email)
        - Dispatcher (push notification)
        - Driver Rajesh (SMS)
```

---

## 5️⃣ **ANALYTICS CONTEXT** 📊

### **Business Responsibility:**
"Provide insights, metrics, and analytics on fleet performance"

### **What it knows:**
- Fleet-wide statistics
- Driver performance metrics
- Vehicle utilization rates
- Trend analysis

### **What it does NOT know:**
- ❌ Raw telemetry data (subscribes to events or queries Telemetry Context)
- ❌ Current assignments (queries Dispatch Context)
- ❌ Alert details (queries Monitoring Context)

### **Example Operations:**

```python
# Analytics Context

class AnalyticsService:
    """Provides fleet analytics and insights"""

    async def calculate_fleet_metrics(
        self,
        fleet_id: UUID,
        time_range: TimeRange
    ) -> FleetMetrics:
        """
        Business Rule: Calculate fleet-wide metrics

        Example:
        - Fleet Manager asks: "How is my fleet performing this week?"
        - Analytics responds:
          - 95% vehicle utilization
          - 87% on-time delivery rate
          - 12 alerts generated
          - Average fuel efficiency: 8 km/L
        """

        # Get all vehicles in fleet (from Fleet Context)
        vehicles = await self.fleet_service.get_vehicles_by_fleet(fleet_id)
        vehicle_ids = [v.vehicle_id for v in vehicles]

        # Get assignments (from Dispatch Context)
        assignments = await self.dispatch_service.get_assignments_in_range(
            vehicle_ids=vehicle_ids,
            time_range=time_range
        )

        # Get telemetry data (from Telemetry Context)
        telemetry_stats = await self.telemetry_service.get_aggregated_stats(
            vehicle_ids=vehicle_ids,
            time_range=time_range
        )

        # Get alerts (from Monitoring Context)
        alerts = await self.monitoring_service.get_alerts_in_range(
            vehicle_ids=vehicle_ids,
            time_range=time_range
        )

        # Calculate metrics (Analytics' business logic)
        return FleetMetrics(
            total_vehicles=len(vehicles),
            active_vehicles=len([a for a in assignments if a.status == "in_progress"]),
            utilization_rate=self._calculate_utilization(vehicles, assignments),
            total_distance_km=telemetry_stats.total_distance_km,
            avg_fuel_efficiency=telemetry_stats.avg_fuel_efficiency,
            total_alerts=len(alerts),
            critical_alerts=len([a for a in alerts if a.severity == "critical"]),
            on_time_delivery_rate=self._calculate_on_time_rate(assignments)
        )

    async def get_driver_performance(
        self,
        driver_id: UUID,
        time_range: TimeRange
    ) -> DriverPerformance:
        """
        Business Rule: Analyze driver performance

        Example:
        - Dispatcher asks: "How is Rajesh performing this month?"
        - Analytics responds:
          - 45 deliveries completed
          - 98% on-time rate
          - 3 speeding alerts
          - Average rating: 4.8/5
        """

        # Get driver assignments (from Dispatch Context)
        assignments = await self.dispatch_service.get_driver_assignments(
            driver_id=driver_id,
            time_range=time_range
        )

        # Get alerts related to driver's vehicles (from Monitoring Context)
        vehicle_ids = [a.vehicle_id for a in assignments]
        alerts = await self.monitoring_service.get_alerts_for_vehicles(
            vehicle_ids=vehicle_ids,
            time_range=time_range
        )

        return DriverPerformance(
            driver_id=driver_id,
            total_deliveries=len(assignments),
            completed_deliveries=len([a for a in assignments if a.status == "completed"]),
            on_time_rate=self._calculate_on_time_rate(assignments),
            total_alerts=len(alerts),
            speeding_alerts=len([a for a in alerts if a.alert_type == "speeding"]),
            avg_delivery_time=self._calculate_avg_delivery_time(assignments)
        )
```

### **Real-World Example:**

**Scenario:** Fleet Manager wants weekly performance report

```
Fleet Manager → Analytics Context: "Show me this week's performance"
    ↓
Analytics Context → Fleet Context: "Give me all vehicles in my fleet"
    ↓
Fleet Context → Analytics Context: [100 vehicles]
    ↓
Analytics Context → Dispatch Context: "Give me all assignments this week"
    ↓
Dispatch Context → Analytics Context: [450 assignments]
    ↓
Analytics Context → Telemetry Context: "Give me aggregated telemetry stats"
    ↓
Telemetry Context → Analytics Context: Total distance: 12,500 km
    ↓
Analytics Context → Monitoring Context: "Give me all alerts this week"
    ↓
Monitoring Context → Analytics Context: [23 alerts]
    ↓
Analytics Context: Calculates metrics
    ↓
Analytics Context → Fleet Manager:
    ✅ 95% vehicle utilization
    ✅ 450 deliveries completed
    ✅ 12,500 km driven
    ✅ 23 alerts (2 critical)
    ✅ 92% on-time delivery rate
```

---

## 6️⃣ **IDENTITY & ACCESS CONTEXT** 🔐

### **Business Responsibility:**
"Manage users, authentication, and authorization"

### **What it knows:**
- User accounts and credentials
- Roles and permissions (RBAC)
- Authentication tokens
- User sessions

### **What it does NOT know:**
- ❌ Fleet or vehicle details (that's Fleet Context)
- ❌ Driver assignments (that's Dispatch Context)
- ❌ Business operations (other contexts)

### **Example Operations:**

```python
# Identity Context

class IdentityService:
    """Manages users and authentication"""

    async def authenticate_user(
        self,
        email: str,
        password: str
    ) -> AuthResult:
        """
        Business Rule: Authenticate user and issue tokens

        Example:
        - User "rajesh@acme.com" logs in
        - System verifies password
        - Issues JWT access token + refresh token
        """

        user = await self.repository.get_user_by_email(email)
        if not user:
            raise AuthenticationError("Invalid credentials")

        if not self._verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid credentials")

        # Generate tokens
        access_token = self._generate_access_token(user)
        refresh_token = self._generate_refresh_token(user)

        # Store refresh token
        await self.repository.save_refresh_token(
            user_id=user.user_id,
            token=refresh_token,
            expires_at=datetime.now() + timedelta(days=30)
        )

        return AuthResult(
            access_token=access_token,
            refresh_token=refresh_token,
            user=user
        )

    async def check_permission(
        self,
        user_id: UUID,
        permission: str
    ) -> bool:
        """
        Business Rule: Check if user has permission

        Example:
        - Dispatcher tries to delete a vehicle
        - System checks: Does DISPATCHER role have "vehicle:delete"? NO
        - Returns: False
        """

        user = await self.repository.get_user_by_id(user_id)
        permissions = await self.repository.get_user_permissions(user.role)

        return permission in permissions

    async def send_notification(
        self,
        user_id: UUID,
        notification_type: str,
        message: str
    ):
        """
        Business Rule: Send notification to user

        Example:
        - Monitoring Context: "Send LOW_FUEL alert to driver"
        - Identity Context: Looks up driver's notification preferences
        - Sends: SMS to driver's phone number
        """

        user = await self.repository.get_user_by_id(user_id)

        # Check user's notification preferences
        if notification_type == "critical_alert":
            # Send SMS for critical alerts
            await self.sms_service.send(
                phone=user.phone_number,
                message=message
            )
        elif notification_type == "info":
            # Send email for info
            await self.email_service.send(
                email=user.email,
                subject="Fleet Notification",
                body=message
            )
```

### **Real-World Example:**

**Scenario:** Driver Rajesh logs in to mobile app

```
Rajesh → Identity Context: Login (email + password)
    ↓
Identity Context: Verifies credentials
    ↓
Identity Context: Generates JWT tokens
    ↓
Identity Context → Rajesh: Access token + Refresh token
    ↓
Rajesh → API Gateway: GET /my-assignments (with access token)
    ↓
API Gateway → Identity Context: "Is this token valid?"
    ↓
Identity Context → API Gateway: "Yes, user_id = <rajesh-id>, role = DRIVER"
    ↓
API Gateway → Dispatch Context: "Get assignments for driver <rajesh-id>"
    ↓
Dispatch Context → API Gateway: [Today's delivery assignment]
    ↓
API Gateway → Rajesh: Your assignment details
```

---

## 7️⃣ **GEOSPATIAL CONTEXT** 🗺️

### **Business Responsibility:**
"Provide location-based queries and geofencing capabilities"

### **What it knows:**
- Geofences and zones
- Distance calculations
- Route optimization
- Spatial queries

### **What it does NOT know:**
- ❌ Current vehicle locations (queries Telemetry Context)
- ❌ Vehicle specifications (queries Fleet Context)
- ❌ Assignment details (queries Dispatch Context)

### **Example Operations:**

```python
# Geospatial Context

class GeospatialService:
    """Provides location-based services"""

    async def find_nearby_vehicles(
        self,
        location: Location,
        radius_km: float,
        vehicle_type: Optional[str] = None
    ) -> List[NearbyVehicle]:
        """
        Business Rule: Find vehicles within radius

        Example:
        - Dispatcher: "Find all refrigerated trucks within 5km of Connaught Place"
        - Geospatial queries: Telemetry for locations, Fleet for vehicle types
        """

        # Get all vehicle locations (from Telemetry Context)
        all_locations = await self.telemetry_service.get_all_latest_locations()

        # Filter by distance (Geospatial's business logic)
        nearby = []
        for vehicle_id, vehicle_location in all_locations.items():
            distance = self._calculate_distance(location, vehicle_location)
            if distance <= radius_km:
                nearby.append({
                    "vehicle_id": vehicle_id,
                    "location": vehicle_location,
                    "distance_km": distance
                })

        # If vehicle_type filter, ask Fleet Context
        if vehicle_type:
            vehicle_ids = [v["vehicle_id"] for v in nearby]
            vehicles = await self.fleet_service.get_vehicles_by_ids(vehicle_ids)

            # Filter by type
            nearby = [
                n for n in nearby
                if vehicles[n["vehicle_id"]].vehicle_type == vehicle_type
            ]

        return sorted(nearby, key=lambda x: x["distance_km"])

    async def check_geofence_violation(
        self,
        vehicle_id: UUID,
        location: Location
    ) -> Optional[GeofenceViolation]:
        """
        Business Rule: Check if vehicle is outside allowed zone

        Example:
        - Truck-A is assigned to deliver in Delhi
        - Geofence: Delhi NCR boundary
        - Truck-A location: Outside Delhi (in Jaipur)
        - Returns: GeofenceViolation
        """

        # Get vehicle's assigned geofence (from Dispatch Context)
        assignment = await self.dispatch_service.get_active_assignment(vehicle_id)
        if not assignment or not assignment.geofence_id:
            return None

        # Check if location is within geofence
        geofence = await self.repository.get_geofence(assignment.geofence_id)
        is_inside = self._point_in_polygon(location, geofence.boundary)

        if not is_inside:
            return GeofenceViolation(
                vehicle_id=vehicle_id,
                geofence_id=geofence.geofence_id,
                location=location,
                detected_at=datetime.now()
            )

        return None
```

### **Real-World Example:**

**Scenario:** Dispatcher wants to find nearest available truck

```
Dispatcher → Geospatial Context: "Find trucks within 10km of Connaught Place"
    ↓
Geospatial Context → Telemetry Context: "Give me all vehicle locations"
    ↓
Telemetry Context → Geospatial Context: [100 vehicle locations]
    ↓
Geospatial Context: Calculates distances using PostGIS
    ↓
Geospatial Context: Filters vehicles within 10km
    ↓
Geospatial Context → Dispatch Context: "Which of these are available?"
    ↓
Dispatch Context → Geospatial Context: [Truck-A, Truck-C are available]
    ↓
Geospatial Context → Dispatcher:
    ✅ Truck-A: 2.3 km away
    ✅ Truck-C: 7.8 km away
```

---

## 🎬 **END-TO-END EXAMPLE: ALL CONTEXTS WORKING TOGETHER**

### **Complete Delivery Scenario**

Let's see how all 7 bounded contexts work together for Rajesh's delivery:

---

### **Step 1: Dispatcher Creates Assignment** (10:00 AM)

```
Dispatcher → Dispatch Context: "Create delivery assignment"
    - Pickup: Connaught Place
    - Delivery: Gurgaon
    - Item: 500kg perishable goods
    - Urgency: High

Dispatch Context → Geospatial Context: "Find trucks within 10km"
    ↓
Geospatial Context → Telemetry Context: "Give me all vehicle locations"
    ↓
Telemetry Context → Geospatial Context: [Truck-A: 2km, Truck-B: 5km, Truck-C: 10km]
    ↓
Geospatial Context → Dispatch Context: [Truck-A, Truck-B, Truck-C]
    ↓
Dispatch Context → Fleet Context: "Which are refrigerated with 500kg+ capacity?"
    ↓
Fleet Context → Dispatch Context: [Truck-A, Truck-B]
    ↓
Dispatch Context → Monitoring Context: "Any alerts on these trucks?"
    ↓
Monitoring Context → Dispatch Context: "Truck-B has LOW_FUEL alert"
    ↓
Dispatch Context: Selects Truck-A (closest, no alerts, suitable)
    ↓
Dispatch Context: Creates assignment (Rajesh + Truck-A)
    ↓
Dispatch Context → Event Bus: "AssignmentCreated" event
    ↓
    ├→ Fleet Context: Mark Truck-A as "assigned"
    ├→ Monitoring Context: Start monitoring this assignment
    ├→ Analytics Context: Update assignment count
    └→ Identity Context: Notify Rajesh (SMS)
```

---

### **Step 2: Rajesh Starts Delivery** (10:30 AM)

```
Rajesh (Mobile App) → Identity Context: Login
    ↓
Identity Context: Authenticates, issues JWT token
    ↓
Rajesh → Dispatch Context: "Start assignment"
    ↓
Dispatch Context: Updates assignment status to "in_progress"
    ↓
Dispatch Context → Event Bus: "AssignmentStarted" event
    ↓
    ├→ Analytics Context: Start tracking delivery time
    └→ Monitoring Context: Enable real-time monitoring
```

---

### **Step 3: Truck Sends Telemetry** (Every 30 seconds)

```
Truck-A GPS → Telemetry Context:
    Location: 28.6315°N, 77.2167°E
    Speed: 60 km/h
    Fuel: 45%
    Engine Temp: 85°C
    ↓
Telemetry Context: Stores in TimescaleDB
    ↓
Telemetry Context: Updates Redis cache
    ↓
Telemetry Context → Event Bus: "TelemetryReceived" event
    ↓
    ├→ Monitoring Context: Checks thresholds (all OK)
    ├→ Analytics Context: Updates real-time dashboard
    └→ Geospatial Context: Updates map position
```

---

### **Step 4: Low Fuel Alert** (11:15 AM)

```
Truck-A GPS → Telemetry Context: Fuel = 8%
    ↓
Telemetry Context → Event Bus: "TelemetryReceived" event (fuel = 8%)
    ↓
Monitoring Context: Receives event
    ↓
Monitoring Context: Checks threshold (8% < 10%? YES!)
    ↓
Monitoring Context: Creates LOW_FUEL alert
    ↓
Monitoring Context → Event Bus: "AlertCreated" event
    ↓
    ├→ Dispatch Context: Flags assignment as "needs attention"
    ├→ Analytics Context: Increments alert count
    └→ Identity Context: Send notifications
        ↓
        Identity Context → Fleet Manager: Email notification
        Identity Context → Dispatcher: Push notification
        Identity Context → Rajesh: SMS "Low fuel, find gas station"
```

---

### **Step 5: Dispatcher Acknowledges Alert** (11:17 AM)

```
Dispatcher → Monitoring Context: "Acknowledge alert"
    Notes: "Driver informed, gas station 2km ahead"
    ↓
Monitoring Context: Updates alert status to "acknowledged"
    ↓
Monitoring Context → Event Bus: "AlertAcknowledged" event
    ↓
    └→ Analytics Context: Update alert resolution time
```

---

### **Step 6: Rajesh Completes Delivery** (12:30 PM)

```
Rajesh (Mobile App) → Dispatch Context: "Complete assignment"
    ↓
Dispatch Context: Updates assignment status to "completed"
    ↓
Dispatch Context → Event Bus: "AssignmentCompleted" event
    ↓
    ├→ Fleet Context: Mark Truck-A as "available"
    ├→ Analytics Context: Calculate delivery metrics
    │   - Delivery time: 2 hours
    │   - Distance: 35 km
    │   - On-time: YES
    │   - Update driver performance
    │
    ├→ Monitoring Context: Stop monitoring assignment
    └→ Identity Context: Notify Fleet Manager
        "Delivery completed successfully"
```

---

### **Step 7: Fleet Manager Views Analytics** (5:00 PM)

```
Fleet Manager → Analytics Context: "Show today's performance"
    ↓
Analytics Context → Fleet Context: "Give me all vehicles"
    ↓
Analytics Context → Dispatch Context: "Give me today's assignments"
    ↓
Analytics Context → Telemetry Context: "Give me aggregated stats"
    ↓
Analytics Context → Monitoring Context: "Give me today's alerts"
    ↓
Analytics Context: Calculates metrics
    ↓
Analytics Context → Fleet Manager:
    ✅ 45 deliveries completed
    ✅ 92% on-time rate
    ✅ 1,250 km driven
    ✅ 5 alerts (1 critical)
    ✅ Average delivery time: 1.8 hours
```

---

## 📊 **CONTEXT INTERACTION SUMMARY**

### **Who Talks to Whom:**

| Context | Depends On | Publishes Events | Subscribes to Events |
|---------|-----------|------------------|---------------------|
| **Fleet** | None | VehicleRegistered, VehicleStatusChanged | AssignmentCreated, AssignmentCompleted |
| **Dispatch** | Fleet, Telemetry, Monitoring | AssignmentCreated, AssignmentCompleted | VehicleStatusChanged, AlertCreated |
| **Telemetry** | None | TelemetryReceived | None |
| **Monitoring** | Fleet (optional) | AlertCreated, AlertAcknowledged | TelemetryReceived |
| **Analytics** | Fleet, Dispatch, Telemetry, Monitoring | None | All events (for metrics) |
| **Identity** | None | UserAuthenticated | AlertCreated (for notifications) |
| **Geospatial** | Telemetry, Fleet, Dispatch | GeofenceViolation | TelemetryReceived |

---

## ✅ **KEY BENEFITS OF BOUNDED CONTEXTS**

### **1. Clear Responsibilities**
- Each context has ONE clear business responsibility
- Easy to understand what each context does
- No confusion about where code belongs

### **2. Loose Coupling**
- Contexts communicate via events or service interfaces
- No direct database access across contexts
- Easy to change one context without breaking others

### **3. Independent Evolution**
- Each context can evolve independently
- Can use different technologies per context
- Can scale contexts independently

### **4. Team Autonomy**
- Different teams can own different contexts
- Clear boundaries reduce conflicts
- Easier to parallelize development

### **5. Easy to Extract**
- Each context can become a microservice
- Minimal refactoring needed
- Clear migration path

---

## 🤔 **SO, DO YOU NEED TO REFACTOR?**

### **Current State:**
- ❌ All 7 contexts mixed in one service
- ❌ No clear boundaries
- ❌ Hard to understand responsibilities

### **After Refactoring:**
- ✅ Clear domain boundaries
- ✅ Easy to understand
- ✅ Easy to test
- ✅ Ready for microservices when needed

### **Effort:**
- **Time:** 2-3 hours
- **Risk:** Low (just moving files)
- **Benefit:** High (better architecture)

---

## 💡 **MY RECOMMENDATION**

**YES, you should refactor to organize by bounded contexts!**

**Why?**
1. ✅ You'll learn Domain-Driven Design (valuable skill)
2. ✅ Your code will be much better organized
3. ✅ Reviewers will be impressed by your architecture
4. ✅ You'll be ready for microservices when needed
5. ✅ It's only 2-3 hours of work

**What I'll help you do:**
1. Create `domains/` directory structure
2. Move repositories to appropriate domains
3. Create event bus for cross-context communication
4. Update imports in API endpoints
5. Test everything still works

---

## 🚀 **NEXT STEPS**

**Option 1: Refactor Now (Recommended)**
- I'll guide you through the refactoring
- We'll organize by bounded contexts
- You'll have a professional architecture

**Option 2: Continue with Phase 3**
- Keep current structure
- Can refactor later
- But will be harder to refactor later

**What would you like to do?**

