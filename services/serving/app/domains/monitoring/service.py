"""
Monitoring Domain - Service Layer

Business logic for:
- Alert management with enriched context
- Alert acknowledgment
- Alert statistics and trends
- Critical alert monitoring
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
import json

from app.domains.monitoring.repository import AlertRepository
from app.domains.monitoring.models import (
    AlertResponse, AlertStatistics, AcknowledgeAlertRequest
)
from app.models.common import PaginationParams, DateRangeFilter


class MonitoringService:
    """
    Monitoring Service - Business Logic for Alert Management
    
    Responsibilities:
    - Manage alerts with enriched context
    - Acknowledge and resolve alerts
    - Calculate alert statistics
    - Monitor critical alerts
    - Cross-domain communication with FleetService and DispatchService
    """
    
    def __init__(
        self,
        alert_repo: AlertRepository,
        fleet_service=None,     # Injected later to avoid circular dependency
        dispatch_service=None,  # Injected later to avoid circular dependency
        redis=None
    ):
        """
        Initialize monitoring service
        
        Args:
            alert_repo: AlertRepository instance
            fleet_service: FleetService instance (optional, for cross-domain calls)
            dispatch_service: DispatchService instance (optional, for cross-domain calls)
            redis: Redis client (optional, for caching)
        """
        self.alert_repo = alert_repo
        self.fleet_service = fleet_service
        self.dispatch_service = dispatch_service
        self.redis = redis
    
    async def get_alerts_with_context(
        self,
        fleet_id: UUID,
        vehicle_id: Optional[UUID] = None,
        severity: Optional[str] = None,
        resolved: Optional[bool] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        pagination: Optional[PaginationParams] = None
    ) -> Dict[str, Any]:
        """
        Get alerts with enriched context (vehicle + driver info)
        
        Business Logic:
        - Get alerts from repository
        - Enrich each alert with vehicle info (cross-domain: FleetService)
        - Enrich each alert with driver info (cross-domain: DispatchService)
        - Return enriched alerts
        
        Args:
            fleet_id: Fleet ID for multi-tenancy
            vehicle_id: Filter by vehicle (optional)
            severity: Filter by severity (optional)
            resolved: Filter by resolution status (optional)
            start_date: Start of date range (optional)
            end_date: End of date range (optional)
            pagination: Pagination parameters
            
        Returns:
            Dictionary with alerts and enriched context
        """
        if not pagination:
            pagination = PaginationParams(page=1, page_size=50)
        
        # Build date range filter
        date_range = None
        if start_date or end_date:
            date_range = DateRangeFilter(
                start_date=start_date or datetime.min,
                end_date=end_date or datetime.utcnow()
            )
        
        # Get alerts
        result = await self.alert_repo.get_alerts(
            fleet_id,
            vehicle_id=vehicle_id,
            severity=severity,
            acknowledged=resolved,
            date_range=date_range,
            pagination=pagination
        )
        
        # Enrich alerts with context
        enriched_alerts = []
        for alert in result.items:
            # Convert vehicle_id from VARCHAR to UUID for cross-domain calls
            try:
                alert_vehicle_id = UUID(alert.vehicle_id)
            except (ValueError, AttributeError):
                # If vehicle_id is not a valid UUID, skip enrichment
                enriched_alerts.append({
                    "alert": alert,
                    "vehicle": None,
                    "driver": None
                })
                continue
            
            # Get vehicle info (cross-domain)
            vehicle = None
            if self.fleet_service:
                try:
                    vehicle = await self.fleet_service.get_vehicle(
                        alert_vehicle_id, fleet_id
                    )
                except Exception:
                    pass
            
            # Get driver info (cross-domain)
            driver = None
            if self.dispatch_service:
                try:
                    driver = await self.dispatch_service.get_current_driver_for_vehicle(
                        alert_vehicle_id, fleet_id
                    )
                except Exception:
                    pass
            
            enriched_alerts.append({
                "alert": alert,
                "vehicle": vehicle,
                "driver": driver
            })
        
        return {
            "items": enriched_alerts,
            "total": result.total,
            "page": result.page,
            "page_size": result.page_size,
            "total_pages": result.total_pages
        }

    async def acknowledge_alert(
        self,
        alert_id: int,
        user_id: UUID,
        fleet_id: UUID,
        notes: Optional[str] = None
    ) -> AlertResponse:
        """
        Acknowledge/resolve an alert

        Business Logic:
        - Acknowledge alert in repository
        - Invalidate Redis cache if used
        - Return updated alert

        Args:
            alert_id: Alert ID
            user_id: User who acknowledged the alert
            fleet_id: Fleet ID for multi-tenancy
            notes: Optional acknowledgment notes

        Returns:
            Updated alert

        Raises:
            ValueError: If alert not found
        """
        # Acknowledge alert
        alert = await self.alert_repo.acknowledge_alert(alert_id, fleet_id)

        if not alert:
            raise ValueError(f"Alert {alert_id} not found in fleet {fleet_id}")

        # Invalidate cache if Redis is available
        if self.redis:
            try:
                # Invalidate statistics cache
                cache_key = f"alert_stats:{fleet_id}"
                await self.redis.delete(cache_key)
            except Exception:
                pass  # Continue even if cache invalidation fails

        return alert

    async def get_alert_statistics(
        self,
        fleet_id: UUID,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> AlertStatistics:
        """
        Get alert statistics with Redis caching

        Business Logic:
        - Check Redis cache first (TTL: 5 minutes)
        - If cache miss, get statistics from repository
        - Cache result in Redis
        - Return statistics

        Args:
            fleet_id: Fleet ID for multi-tenancy
            start_date: Start of period (default: 30 days ago)
            end_date: End of period (default: now)

        Returns:
            Alert statistics
        """
        # Default date range: last 30 days
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            start_date = end_date - timedelta(days=30)

        # Check cache
        cache_key = f"alert_stats:{fleet_id}:{start_date.date()}:{end_date.date()}"
        if self.redis:
            try:
                cached_data = await self.redis.get(cache_key)
                if cached_data:
                    data = json.loads(cached_data.decode('utf-8'))
                    return AlertStatistics(**data)
            except Exception:
                pass  # Continue to database if cache fails

        # Get statistics from repository
        date_range = DateRangeFilter(start_date=start_date, end_date=end_date)
        stats = await self.alert_repo.get_alert_statistics(fleet_id, date_range)

        # Cache result (TTL: 5 minutes)
        if stats and self.redis:
            try:
                await self.redis.setex(
                    cache_key,
                    300,  # 5 minutes
                    json.dumps(stats.model_dump(), default=str)
                )
            except Exception:
                pass  # Continue even if caching fails

        return stats

    async def get_critical_alerts(
        self,
        fleet_id: UUID,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get unacknowledged critical alerts with enriched context

        Business Logic:
        - Filter by severity='critical' and resolved=False
        - Enrich with vehicle and driver info
        - Return list of critical alerts

        Args:
            fleet_id: Fleet ID for multi-tenancy
            limit: Maximum number of alerts to return

        Returns:
            List of critical alerts with context
        """
        # Get critical unresolved alerts
        pagination = PaginationParams(page=1, page_size=limit)
        result = await self.alert_repo.get_alerts(
            fleet_id,
            severity="critical",
            acknowledged=False,
            pagination=pagination
        )

        # Enrich with context
        enriched_alerts = []
        for alert in result.items:
            # Convert vehicle_id from VARCHAR to UUID
            try:
                alert_vehicle_id = UUID(alert.vehicle_id)
            except (ValueError, AttributeError):
                enriched_alerts.append({
                    "alert": alert,
                    "vehicle": None,
                    "driver": None
                })
                continue

            # Get vehicle info
            vehicle = None
            if self.fleet_service:
                try:
                    vehicle = await self.fleet_service.get_vehicle(
                        alert_vehicle_id, fleet_id
                    )
                except Exception:
                    pass

            # Get driver info
            driver = None
            if self.dispatch_service:
                try:
                    driver = await self.dispatch_service.get_current_driver_for_vehicle(
                        alert_vehicle_id, fleet_id
                    )
                except Exception:
                    pass

            enriched_alerts.append({
                "alert": alert,
                "vehicle": vehicle,
                "driver": driver
            })

        return enriched_alerts

    async def get_alert_trends(
        self,
        fleet_id: UUID,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        group_by: str = "day"
    ) -> List[Dict[str, Any]]:
        """
        Get alert trends over time for analytics

        Business Logic:
        - Group alerts by time period (day/week/month)
        - Calculate trend metrics
        - Return trend data for charts

        Args:
            fleet_id: Fleet ID for multi-tenancy
            start_date: Start of period (default: 30 days ago)
            end_date: End of period (default: now)
            group_by: Grouping interval: 'day', 'week', 'month'

        Returns:
            List of trend data points
        """
        # Default date range: last 30 days
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            start_date = end_date - timedelta(days=30)

        # Validate group_by parameter
        if group_by not in ["day", "week", "month"]:
            group_by = "day"

        # Get all alerts in date range
        date_range = DateRangeFilter(start_date=start_date, end_date=end_date)
        pagination = PaginationParams(page=1, page_size=10000)  # Get all alerts
        result = await self.alert_repo.get_alerts(
            fleet_id,
            date_range=date_range,
            pagination=pagination
        )

        # Group alerts by time period
        trends = {}
        for alert in result.items:
            # Determine time bucket
            if group_by == "day":
                bucket = alert.timestamp.date()
            elif group_by == "week":
                bucket = alert.timestamp.date() - timedelta(days=alert.timestamp.weekday())
            else:  # month
                bucket = alert.timestamp.date().replace(day=1)

            # Initialize bucket if not exists
            if bucket not in trends:
                trends[bucket] = {
                    "period": bucket,
                    "total": 0,
                    "critical": 0,
                    "warning": 0,
                    "info": 0,
                    "resolved": 0,
                    "unresolved": 0
                }

            # Increment counters
            trends[bucket]["total"] += 1
            if alert.severity == "critical":
                trends[bucket]["critical"] += 1
            elif alert.severity == "warning":
                trends[bucket]["warning"] += 1
            else:
                trends[bucket]["info"] += 1

            if alert.resolved:
                trends[bucket]["resolved"] += 1
            else:
                trends[bucket]["unresolved"] += 1

        # Convert to sorted list
        trend_list = sorted(trends.values(), key=lambda x: x["period"])

        # Convert date objects to strings for JSON serialization
        for trend in trend_list:
            trend["period"] = str(trend["period"])

        return trend_list

