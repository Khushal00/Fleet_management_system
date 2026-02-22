"""
API v1 Router

Combines all endpoint modules into a single router.
"""
from fastapi import APIRouter

# Import endpoint modules
from .endpoints import auth, vehicles, fleets, alerts, geospatial, analytics, dispatch, websocket

router = APIRouter()

# Include all endpoint routers
router.include_router(auth.router, prefix="/auth", tags=["authentication"])
router.include_router(vehicles.router, prefix="/vehicles", tags=["vehicles"])
router.include_router(fleets.router, prefix="/fleets", tags=["fleets"])
router.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
router.include_router(geospatial.router, prefix="/geospatial", tags=["geospatial"])
router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
router.include_router(dispatch.router, prefix="/dispatch", tags=["dispatch"])
router.include_router(websocket.router, prefix="/ws", tags=["websocket"])
