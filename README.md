# Fleet Monitor System

A modern, scalable fleet monitoring system built with microservices architecture, featuring real-time telemetry ingestion, analytics, geospatial queries, and smart dispatch capabilities.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         CLIENTS                              │
│  (Web App, Mobile App, Third-party Integrations)            │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    API GATEWAY (Port 8000)                   │
│  • Request Routing  • Rate Limiting  • CORS  • Health       │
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
└────────┬────────────────┘  └────────┬────────────────┘
         │                            │
         └────────────┬───────────────┘
                      ▼
         ┌────────────────────────┐
         │  DATA LAYER            │
         │  • PostgreSQL          │
         │  • TimescaleDB         │
         │  • PostGIS             │
         │  • Redis               │
         └────────────────────────┘
```

## ✨ Features

### Core Features
- ✅ **Real-time Telemetry Ingestion** - High-throughput vehicle data ingestion
- ✅ **Time-Series Analytics** - TimescaleDB-powered analytics
- ✅ **Geospatial Queries** - PostGIS-based location tracking and geofencing
- ✅ **Smart Dispatch** - Multi-criteria vehicle matching algorithm
- ✅ **Multi-tenancy** - Fleet-level data isolation
- ✅ **RBAC** - 4-role permission system (Super Admin, Fleet Manager, Dispatcher, Driver)

### Modern Architecture Patterns
- ✅ **API Gateway** - Single entry point with rate limiting
- ✅ **Microservices** - Modular, scalable service design
- ✅ **Event-Driven** - Redis Pub/Sub for real-time updates
- ✅ **Repository Pattern** - Clean data access layer
- ✅ **Health Checks** - Kubernetes-ready health endpoints

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- PostgreSQL 14+ (with TimescaleDB & PostGIS)
- Redis 7+

### Option 1: Docker Compose (Recommended)

```bash
# Clone the repository
git clone <your-repo-url>
cd fleet_monitor_system

# Start all services
docker-compose up -d

# Check service health
curl http://localhost:8000/health/services

# View logs
docker-compose logs -f
```

**Services will be available at:**
- API Gateway: http://localhost:8000
- Ingestion Service: http://localhost:8001
- Serving Service: http://localhost:8002
- PostgreSQL: localhost:5432
- Redis: localhost:6379

### Option 2: Local Development

```bash
# 1. Start PostgreSQL and Redis
docker-compose up -d postgres redis

# 2. Create virtual environment
python -m venv project_venv
source project_venv/bin/activate  # On Windows: project_venv\Scripts\activate

# 3. Install dependencies for each service
cd services/ingestion
pip install -r requirements.txt

cd ../serving
pip install -r requirements.txt

cd ../api_gateway
pip install -r requirements.txt

# 4. Initialize database
cd ../ingestion
python scripts/init_db.py

cd ../serving
python scripts/init_db.py

# 5. Start services (in separate terminals)
# Terminal 1: Ingestion
cd services/ingestion
uvicorn app.main:app --port 8001 --reload

# Terminal 2: Serving
cd services/serving
uvicorn app.main:app --port 8002 --reload

# Terminal 3: API Gateway
cd services/api_gateway
uvicorn app.main:app --port 8000 --reload
```

## 📚 Documentation

- [Architecture Overview](docs/MODERN_ARCHITECTURE_IMPROVEMENTS.md)
- [Serving Layer Implementation Plan](docs/SERVING_LAYER_IMPLEMENTATION_PLAN.md)
- [API Gateway README](services/api_gateway/README.md)
- [Phase 1 Complete](services/serving/PHASE1_COMPLETE.md)
- [Phase 2 Complete](services/serving/PHASE2_COMPLETE.md)

## 🧪 Testing

```bash
# Run all tests
pytest

# Run specific service tests
cd services/serving
pytest tests/ -v

# Run repository verification
python scripts/verify_repositories.py
```

## 📊 Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **AsyncPG** - Async PostgreSQL driver
- **Redis** - Caching and pub/sub
- **Pydantic** - Data validation

### Database
- **PostgreSQL 14** - Primary database
- **TimescaleDB** - Time-series extension
- **PostGIS** - Geospatial extension

### DevOps
- **Docker** - Containerization
- **Docker Compose** - Multi-container orchestration

## 🔐 Security

- **JWT Authentication** - Secure token-based auth
- **RBAC** - Role-based access control
- **Multi-tenancy** - Fleet-level data isolation
- **Rate Limiting** - Redis-based rate limiting
- **Password Hashing** - Bcrypt password hashing

## 📈 Performance

- **Connection Pooling** - AsyncPG connection pools
- **Redis Caching** - Multi-level caching strategy
- **Spatial Indexing** - PostGIS GIST indexes
- **Time-Series Optimization** - TimescaleDB hypertables

## 🛣️ Roadmap

- [x] Phase 1: Foundation Setup
- [x] Phase 2: Data Access Layer (Repositories)
- [x] API Gateway Implementation
- [ ] Phase 3: Business Logic Layer (Services)
- [ ] Phase 4: Authentication & Security
- [ ] Phase 5: REST API Endpoints
- [ ] Phase 6: GraphQL API (Optional)
- [ ] Phase 7: WebSocket Real-time Updates (Optional)
- [ ] Phase 8: Integration Testing

## 🤝 Contributing

This is a learning project. Contributions and suggestions are welcome!

## 📝 License

MIT License

## 👨‍💻 Author

Built as a learning project to understand modern microservices architecture, time-series databases, and geospatial queries.

