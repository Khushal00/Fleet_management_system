"""
Base Repository with common database operations and multi-tenancy enforcement

Provides:
- Generic CRUD operations
- Automatic fleet_id filtering for multi-tenancy
- Pagination support
- Transaction management
- Error handling
"""
from typing import Optional, List, Dict, Any, TypeVar, Generic
from uuid import UUID
import asyncpg
from asyncpg import Connection, Pool

from app.models.common import PaginationParams, PaginatedResponse


T = TypeVar('T')


class BaseRepository(Generic[T]):
    """
    Base repository with common database operations
    All repositories should inherit from this class
    """
    
    def __init__(self, db: Connection):
        """
        Initialize repository with database connection
        
        Args:
            db: AsyncPG database connection
        """
        self.db = db
    
    async def _fetchrow(self, query: str, *args) -> Optional[asyncpg.Record]:
        """Execute query and return single row"""
        try:
            return await self.db.fetchrow(query, *args)
        except Exception as e:
            raise Exception(f"Database query failed: {str(e)}")
    
    async def _fetch(self, query: str, *args) -> List[asyncpg.Record]:
        """Execute query and return multiple rows"""
        try:
            return await self.db.fetch(query, *args)
        except Exception as e:
            raise Exception(f"Database query failed: {str(e)}")
    
    async def _fetchval(self, query: str, *args) -> Any:
        """Execute query and return single value"""
        try:
            return await self.db.fetchval(query, *args)
        except Exception as e:
            raise Exception(f"Database query failed: {str(e)}")
    
    async def _execute(self, query: str, *args) -> str:
        """Execute query without returning results"""
        try:
            return await self.db.execute(query, *args)
        except Exception as e:
            raise Exception(f"Database query failed: {str(e)}")
    
    def _record_to_dict(self, record: Optional[asyncpg.Record]) -> Optional[Dict[str, Any]]:
        """Convert asyncpg Record to dictionary"""
        if record is None:
            return None
        return dict(record)
    
    def _records_to_list(self, records: List[asyncpg.Record]) -> List[Dict[str, Any]]:
        """Convert list of asyncpg Records to list of dictionaries"""
        return [dict(record) for record in records]
    
    async def exists(self, table: str, id_column: str, id_value: UUID, fleet_id: UUID) -> bool:
        """
        Check if record exists with multi-tenancy enforcement
        
        Args:
            table: Table name
            id_column: ID column name
            id_value: ID value to check
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            True if record exists, False otherwise
        """
        query = f"""
            SELECT EXISTS(
                SELECT 1 FROM {table}
                WHERE {id_column} = $1 AND fleet_id = $2
            )
        """
        return await self._fetchval(query, id_value, fleet_id)
    
    async def count(self, table: str, fleet_id: UUID, filters: Optional[Dict[str, Any]] = None) -> int:
        """
        Count records with multi-tenancy enforcement
        
        Args:
            table: Table name
            fleet_id: Fleet ID for multi-tenancy
            filters: Additional filters (optional)
            
        Returns:
            Count of records
        """
        query = f"SELECT COUNT(*) FROM {table} WHERE fleet_id = $1"
        params = [fleet_id]
        
        if filters:
            for i, (key, value) in enumerate(filters.items(), start=2):
                query += f" AND {key} = ${i}"
                params.append(value)
        
        return await self._fetchval(query, *params)
    
    async def paginate(
        self,
        query: str,
        count_query: str,
        params: List[Any],
        pagination: PaginationParams
    ) -> PaginatedResponse:
        """
        Execute paginated query
        
        Args:
            query: SELECT query (without LIMIT/OFFSET)
            count_query: COUNT query
            params: Query parameters
            pagination: Pagination parameters
            
        Returns:
            Paginated response with data and metadata
        """
        # Get total count
        total = await self._fetchval(count_query, *params)

        # Add pagination to query
        paginated_query = f"{query} LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}"
        paginated_params = params + [pagination.limit, pagination.offset]

        # Execute query
        rows = await self._fetch(paginated_query, *paginated_params)
        items = self._records_to_list(rows)

        return PaginatedResponse(
            items=items,
            total=total,
            page=pagination.page,
            limit=pagination.limit,
            total_pages=(total + pagination.limit - 1) // pagination.limit
        )

