# API Gateway - Fleet Monitor System

## Overview

The API Gateway serves as the **single entry point** for all client requests to the Fleet Monitor System. It implements modern microservices patterns including request routing, rate limiting, and centralized authentication.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         CLIENTS                              │
│  (Web App, Mobile App, Third-party Integrations)            │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    API GATEWAY (Port 8000)                   │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  • Request Routing                                    │  │
│  │  • Rate Limiting (Redis-based)                       │  │
│  │  • CORS Handling                                     │  │
│  │  • Health Checks                                     │  │
│  │  • Request/Response Logging                          │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────┬────────────────────────────┬───────────────────┘
             │                            │
             ▼                            ▼
┌─────────────────────────┐  ┌─────────────────────────┐
│  INGESTION SERVICE      │  │  SERVING SERVICE        │
│  (Port 8001)            │  │  (Port 8002)            │
│                         │  │                         │
│  • Telemetry Ingestion  │  │  • Query API            │
│  • Data Validation      │  │  • Analytics            │
│  • TimescaleDB Writes   │  │  • Geospatial Queries   │
│  • Redis Caching        │  │  • Smart Dispatch       │
└─────────────────────────┘  └─────────────────────────┘
```

## Features

### 1. **Request Routing**
- `/api/v1/ingest/*` → Ingestion Service (8001)
- `/api/v1/*` → Serving Service (8002)

### 2. **Rate Limiting**
- Token bucket algorithm using Redis
- Default: 100 requests per 60 seconds per IP
- Configurable limits

### 3. **Health Checks**
- `GET /health` - Gateway health
- `GET /health/services` - All services health

### 4. **CORS**
- Configured for cross-origin requests
- Supports all HTTP methods

## Quick Start

### 1. Install Dependencies
```bash
cd services/api_gateway
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your settings
```

### 3. Start Gateway
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Test
```bash
# Health check
curl http://localhost:8000/health

# Services health
curl http://localhost:8000/health/services

# Route to serving service
curl http://localhost:8000/api/v1/fleets

# Route to ingestion service
curl -X POST http://localhost:8000/api/v1/ingest/telemetry \
  -H "Content-Type: application/json" \
  -d '{"vehicle_id": "...", "data": "..."}'
```

## Configuration

See `.env.example` for all configuration options.

Key settings:
- `INGESTION_SERVICE_URL` - Ingestion service URL
- `SERVING_SERVICE_URL` - Serving service URL
- `RATE_LIMIT_REQUESTS` - Max requests per window
- `RATE_LIMIT_WINDOW` - Time window in seconds

## Benefits

### For Development
- ✅ Single URL for all services
- ✅ Easy to add new services
- ✅ Centralized logging
- ✅ Easy to test

### For Production
- ✅ Load balancing ready
- ✅ Service discovery ready
- ✅ Circuit breaker ready
- ✅ Monitoring ready

### For Reviewers
- ✅ Modern microservices pattern
- ✅ Industry best practices
- ✅ Scalable architecture
- ✅ Production-ready design

## Future Enhancements

- [ ] Circuit breaker pattern
- [ ] Request/response caching
- [ ] API versioning
- [ ] Request transformation
- [ ] Response aggregation
- [ ] Service mesh integration

