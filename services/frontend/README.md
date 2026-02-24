# Frontend Service (Fleet Pulse)

React + Vite frontend connected to serving backend.

## Features
- Login with JWT (`/api/v1/auth/login`)
- Dashboard KPIs + health + overview
- Vehicles list
- Alerts list + acknowledge action
- Live monitor via WebSocket
- Analytics from REST + GraphQL

## Local Run

1. Ensure backend is running:
- Serving: `http://localhost:8002`
- Ingestion (optional for live stream generation): `http://localhost:8001`

2. Install Node.js 18+ (if not installed).

3. Install dependencies:
```bash
cd services/frontend
npm install
```

4. Configure API base URL:
```bash
cp .env.example .env
```

5. Start frontend:
```bash
npm run dev
```

6. Open:
- `http://localhost:3000`

## Default Demo Login
- Email: `manager@fleet1.com`
- Password: `TestPass123!`

(You can change these on login screen.)
