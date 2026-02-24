"""
Monitoring Domain - Repository

Contains all data access operations for:
- Alert queries with filtering
- Alert acknowledgment
- Alert statistics
- Unacknowledged alert counts
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta

from app.repositories.base import BaseRepository
from app.domains.monitoring.models import AlertResponse, AlertStatistics
from app.models.common import PaginationParams, PaginatedResponse, DateRangeFilter


class AlertRepository(BaseRepository):
    """Repository for alert operations"""
    
    def __init__(self, db, redis=None):
        """
        Initialize alert repository
        
        Args:
            db: Database connection
            redis: Redis client (optional)
        """
        super().__init__(db)
        self.redis = redis
    
    async def get_alert(self, alert_id: int, fleet_id: UUID) -> Optional[AlertResponse]:
        """
        Get alert by ID with multi-tenancy enforcement
        
        Args:
            alert_id: Alert ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Alert information or None if not found
        """
        query = """
            SELECT id, timestamp, vehicle_id, fleet_id, alert_type, severity,
                   message, metadata, resolved, resolved_at, created_at
            FROM vehicle_alerts
            WHERE id = $1 AND fleet_id = $2
        """
        row = await self._fetchrow(query, alert_id, str(fleet_id))
        
        if not row:
            return None
        
        return AlertResponse(**self._record_to_dict(row))
    
    async def get_alerts(
        self,
        fleet_id: UUID,
        vehicle_id: Optional[UUID] = None,
        severity: Optional[str] = None,
        acknowledged: Optional[bool] = None,
        date_range: Optional[DateRangeFilter] = None,
        pagination: Optional[PaginationParams] = None
    ) -> PaginatedResponse:
        """
        Get alerts with optional filters
        
        Args:
            fleet_id: Fleet ID for multi-tenancy
            vehicle_id: Filter by vehicle (optional)
            severity: Filter by severity (optional)
            acknowledged: Filter by acknowledgment status (optional)
            date_range: Filter by date range (optional)
            pagination: Pagination parameters
            
        Returns:
            Paginated list of alerts
        """
        conditions = ["fleet_id = $1"]
        params = [str(fleet_id)]
        param_idx = 2
        
        if vehicle_id:
            conditions.append(f"vehicle_id = ${param_idx}")
            params.append(str(vehicle_id))
            param_idx += 1
        
        if severity:
            conditions.append(f"severity = ${param_idx}")
            params.append(severity)
            param_idx += 1
        
        if acknowledged is not None:
            conditions.append(f"resolved = ${param_idx}")
            params.append(acknowledged)
            param_idx += 1
        
        if date_range:
            if date_range.start_date:
                conditions.append(f"timestamp >= ${param_idx}")
                params.append(date_range.start_date)
                param_idx += 1
            if date_range.end_date:
                conditions.append(f"timestamp <= ${param_idx}")
                params.append(date_range.end_date)
                param_idx += 1
        
        where_clause = " AND ".join(conditions)
        
        query = f"""
            SELECT id, timestamp, vehicle_id, fleet_id, alert_type, severity,
                   message, metadata, resolved, resolved_at, created_at
            FROM vehicle_alerts
            WHERE {where_clause}
            ORDER BY timestamp DESC
        """
        
        count_query = f"SELECT COUNT(*) FROM vehicle_alerts WHERE {where_clause}"
        
        return await self.paginate(query, count_query, params, pagination)
    
    async def acknowledge_alert(
        self,
        alert_id: int,
        fleet_id: UUID,
        acknowledged_by: UUID,
        notes: Optional[str] = None
    ) -> Optional[AlertResponse]:
        """
        Acknowledge an alert
        
        Args:
            alert_id: Alert ID
            fleet_id: Fleet ID for multi-tenancy
            acknowledged_by: User ID who acknowledged
            notes: Optional acknowledgment notes
            
        Returns:
            Updated alert information or None if not found
        """
        query = """
            UPDATE vehicle_alerts
            SET resolved = true, resolved_at = NOW()
            WHERE id = $1 AND fleet_id = $2
            RETURNING id, timestamp, vehicle_id, fleet_id, alert_type, severity,
                      message, metadata, resolved, resolved_at, created_at
        """
        row = await self._fetchrow(query, alert_id, str(fleet_id))
        
        if not row:
            return None
        
        # Invalidate cache if using Redis
        if self.redis:
            await self.redis.delete(f"fleet:{fleet_id}:unacknowledged_alerts")

        return AlertResponse(**self._record_to_dict(row))

    async def get_unacknowledged_count(self, fleet_id: UUID) -> int:
        """
        Get count of unacknowledged alerts for a fleet

        Args:
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Count of unacknowledged alerts
        """
        # Try cache first
        cache_key = f"fleet:{fleet_id}:unacknowledged_alerts"
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                return int(cached)

        query = """
            SELECT COUNT(*)
            FROM vehicle_alerts
            WHERE fleet_id = $1 AND resolved = false
        """
        count = await self._fetchval(query, str(fleet_id))

        # Cache the result
        if self.redis:
            await self.redis.setex(cache_key, 60, str(count))

        return count

    async def get_alert_statistics(
        self,
        fleet_id: UUID,
        date_range: DateRangeFilter
    ) -> AlertStatistics:
        """
        Get alert statistics for a fleet

        Args:
            fleet_id: Fleet ID for multi-tenancy
            date_range: Date range for statistics

        Returns:
            Alert statistics
        """
        query = """
            SELECT
                COUNT(*) AS total_alerts,
                COUNT(CASE WHEN severity = 'critical' THEN 1 END) AS critical_alerts,
                COUNT(CASE WHEN severity = 'warning' THEN 1 END) AS warning_alerts,
                COUNT(CASE WHEN severity = 'info' THEN 1 END) AS info_alerts,
                COUNT(CASE WHEN resolved = true THEN 1 END) AS acknowledged_alerts,
                COUNT(CASE WHEN resolved = false THEN 1 END) AS unacknowledged_alerts
            FROM vehicle_alerts
            WHERE fleet_id = $1
                AND timestamp >= $2
                AND timestamp <= $3
        """

        row = await self._fetchrow(
            query,
            str(fleet_id),
            date_range.start_date,
            date_range.end_date
        )

        stats_data = self._record_to_dict(row)
        stats_data['fleet_id'] = fleet_id
        stats_data['period_start'] = date_range.start_date
        stats_data['period_end'] = date_range.end_date

        # Rename fields to match AlertStatistics model
        stats_data['resolved_alerts'] = stats_data.pop('acknowledged_alerts')
        stats_data['unresolved_alerts'] = stats_data.pop('unacknowledged_alerts')

        # Add optional fields
        stats_data['avg_resolution_time_minutes'] = None  # Would need to calculate from resolved_at - timestamp
        stats_data['most_common_alert_type'] = None  # Would need additional query

        return AlertStatistics(**stats_data)

    async def get_alert_queue(
        self,
        fleet_id: UUID,
        high_priority_age_minutes: int = 15,
        limit: int = 100,
    ) -> dict:
        """
        Build categorized alert queue for operations monitoring.

        Returns:
            {
              "high_priority": [...],
              "open_critical": [...],
              "open_warning": [...],
              "open_info": [...],
              "recently_resolved": [...],
              "counts": {...}
            }
        """
        hp_before = datetime.utcnow() - timedelta(minutes=high_priority_age_minutes)
        fleet = str(fleet_id)

        base_select = """
            SELECT id, timestamp, vehicle_id, fleet_id, alert_type, severity,
                   message, metadata, resolved, resolved_at, created_at
            FROM vehicle_alerts
            WHERE fleet_id = $1
        """

        high_priority_query = (
            base_select
            + """
              AND resolved = false
              AND severity = 'critical'
              AND COALESCE(created_at, timestamp) <= $2
            ORDER BY COALESCE(created_at, timestamp) ASC
            LIMIT $3
            """
        )
        open_critical_query = (
            base_select
            + """
              AND resolved = false
              AND severity = 'critical'
              AND COALESCE(created_at, timestamp) > $2
            ORDER BY timestamp DESC
            LIMIT $3
            """
        )
        open_warning_query = (
            base_select
            + """
              AND resolved = false
              AND severity = 'warning'
            ORDER BY timestamp DESC
            LIMIT $2
            """
        )
        open_info_query = (
            base_select
            + """
              AND resolved = false
              AND severity = 'info'
            ORDER BY timestamp DESC
            LIMIT $2
            """
        )
        resolved_query = (
            base_select
            + """
              AND resolved = true
            ORDER BY COALESCE(resolved_at, timestamp) DESC
            LIMIT $2
            """
        )

        high_priority_rows = await self._fetch(high_priority_query, fleet, hp_before, limit)
        open_critical_rows = await self._fetch(open_critical_query, fleet, hp_before, limit)
        open_warning_rows = await self._fetch(open_warning_query, fleet, limit)
        open_info_rows = await self._fetch(open_info_query, fleet, limit)
        resolved_rows = await self._fetch(resolved_query, fleet, limit)

        counts_row = await self._fetchrow(
            """
            SELECT
                COUNT(*) FILTER (WHERE resolved = false) AS open_total,
                COUNT(*) FILTER (WHERE resolved = false AND severity = 'critical') AS open_critical_total,
                COUNT(*) FILTER (WHERE resolved = false AND severity = 'warning') AS open_warning_total,
                COUNT(*) FILTER (WHERE resolved = false AND severity = 'info') AS open_info_total,
                COUNT(*) FILTER (
                    WHERE resolved = false
                      AND severity = 'critical'
                      AND COALESCE(created_at, timestamp) <= $2
                ) AS high_priority_total
            FROM vehicle_alerts
            WHERE fleet_id = $1
            """,
            fleet,
            hp_before,
        )

        return {
            "high_priority": [self._record_to_dict(r) for r in high_priority_rows],
            "open_critical": [self._record_to_dict(r) for r in open_critical_rows],
            "open_warning": [self._record_to_dict(r) for r in open_warning_rows],
            "open_info": [self._record_to_dict(r) for r in open_info_rows],
            "recently_resolved": [self._record_to_dict(r) for r in resolved_rows],
            "counts": self._record_to_dict(counts_row) if counts_row else {
                "open_total": 0,
                "open_critical_total": 0,
                "open_warning_total": 0,
                "open_info_total": 0,
                "high_priority_total": 0,
            },
            "high_priority_age_minutes": high_priority_age_minutes,
            "limit": limit,
        }
