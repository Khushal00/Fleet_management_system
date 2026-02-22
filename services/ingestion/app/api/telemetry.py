"""
Telemetry ingestion endpoint

LAYER 1: API/Ingestion Layer
- Receive POST /telemetry
- Authenticate (check API key)
- Validate (Pydantic automatic)
- Enqueue (push to ARQ queue)
- Return 202 Accepted
"""
from fastapi import APIRouter, HTTPException, Header, status
from datetime import datetime

from app.models import TelemetryPayload, TelemetryResponse
from app.config import settings
from app.queue import queue

router = APIRouter()


@router.post("/telemetry", status_code=status.HTTP_202_ACCEPTED, response_model=TelemetryResponse)
async def receive_telemetry(
    payload: TelemetryPayload,
    x_api_key: str = Header(..., description="API key for authentication")
) -> TelemetryResponse:
    """
    Receive vehicle telemetry data
    
    This endpoint implements Layer 1 of the ingestion pipeline:
    1. Authenticate - Validate API key
    2. Validate - Pydantic validates payload structure automatically
    3. Enqueue - Push to ARQ queue for async processing
    4. Return 202 - Acknowledge receipt immediately
    
    Args:
        payload: Telemetry data from vehicle
        x_api_key: API key from request header
        
    Returns:
        TelemetryResponse with acceptance confirmation
        
    Raises:
        HTTPException 401: Invalid API key
        HTTPException 422: Invalid payload structure (Pydantic validation)
    """
    
    # ============================================
    # STEP 1: AUTHENTICATE
    # ============================================
    if x_api_key not in settings.api_keys_list:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    
    # ============================================
    # STEP 2: VALIDATE
    # ============================================
    # Already done automatically by Pydantic!
    # If we reach here, payload is valid
    
    # ============================================
    # STEP 3: ENQUEUE
    # ============================================
    try:
        # Convert Pydantic model to dict for queue
        payload_dict = payload.model_dump(mode='json')

        # Enqueue to ARQ for async processing
        job_id = await queue.enqueue_telemetry(payload_dict)

        # Log successful enqueue
        print(f"📥 Enqueued telemetry from {payload.vehicle_id} (fleet: {payload.fleet_id}) → Job ID: {job_id}")

    except Exception as e:
        # If queue fails, return 503 Service Unavailable
        print(f"❌ Failed to enqueue telemetry: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Queue service unavailable: {str(e)}"
        )

    # ============================================
    # STEP 4: RETURN 202 ACCEPTED
    # ============================================
    return TelemetryResponse(
        status="accepted",
        message="Telemetry data queued for processing",
        vehicle_id=str(payload.vehicle_id),
        timestamp=datetime.utcnow()
    )

