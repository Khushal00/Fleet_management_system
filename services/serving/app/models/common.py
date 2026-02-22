"""
Common Pydantic models used across the application

Includes:
- Pagination models
- Filter models
- Standard response models
"""
from pydantic import BaseModel, Field
from typing import List, Any, Optional, Generic, TypeVar
from datetime import datetime
from uuid import UUID


# Generic type for paginated responses
T = TypeVar('T')


class PaginationParams(BaseModel):
    """Pagination parameters for list endpoints"""
    page: int = Field(1, ge=1, description="Page number (1-indexed)")
    limit: int = Field(20, ge=1, le=100, description="Items per page")
    
    @property
    def offset(self) -> int:
        """Calculate offset for database queries"""
        return (self.page - 1) * self.limit


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response"""
    items: List[T] = Field(..., description="List of items")
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    limit: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")
    
    @classmethod
    def create(cls, items: List[T], total: int, page: int, limit: int):
        """Create paginated response with calculated total_pages"""
        total_pages = (total + limit - 1) // limit  # Ceiling division
        return cls(
            items=items,
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages
        )


class DateRangeFilter(BaseModel):
    """Date range filter for time-series queries"""
    start_date: Optional[datetime] = Field(None, description="Start date (inclusive)")
    end_date: Optional[datetime] = Field(None, description="End date (inclusive)")


class SuccessResponse(BaseModel):
    """Standard success response"""
    status: str = Field("success", description="Response status")
    message: str = Field(..., description="Success message")
    data: Optional[Any] = Field(None, description="Response data")


class ErrorResponse(BaseModel):
    """Standard error response"""
    status: str = Field("error", description="Response status")
    message: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    code: Optional[str] = Field(None, description="Error code")


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Service version")
    timestamp: datetime = Field(..., description="Current server time")
    dependencies: dict = Field(..., description="Status of dependencies")


class LocationPoint(BaseModel):
    """Geographic location point"""
    latitude: float = Field(..., ge=-90, le=90, description="Latitude in degrees")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude in degrees")
    
    class Config:
        json_schema_extra = {
            "example": {
                "latitude": 28.7041,
                "longitude": 77.1025
            }
        }


class TimeRange(BaseModel):
    """Time range for queries"""
    start_time: datetime = Field(..., description="Start time (inclusive)")
    end_time: datetime = Field(..., description="End time (inclusive)")

