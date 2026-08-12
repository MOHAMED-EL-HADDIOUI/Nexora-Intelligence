<p align="center">
  <img src="assets/logo.svg" alt="Nexora Intelligence Logo" width="160"/>
</p>

<h1 align="center">Nexora Intelligence - AI-Powered Business Intelligence Platform</h1>

<p align="center">
  <a href="https://github.com/MOHAMED-EL-HADDIOUI/Nexora-Intelligence"><img src="https://img.shields.io/badge/GitHub-Nexora%20Intelligence-181717?logo=github&logoColor=white" alt="GitHub"></a>
  <a href="https://www.linkedin.com/in/mohamed-el-haddioui-ba8ba8170/"><img src="https://img.shields.io/badge/LinkedIn-Mohamed%20El%20Haddioui-0A66C2?logo=linkedin&logoColor=white" alt="LinkedIn"></a>
</p>

A modern, production-grade Business Intelligence platform that lets non-technical users connect their business data and ask questions in plain language, getting back charts, dashboards, and AI-generated narrative insights.

## Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL 15 with asyncpg
- **ORM**: SQLAlchemy 2.0 (async)
- **Migrations**: Alembic
- **Auth**: JWT with refresh tokens, bcrypt password hashing
- **Cache/Queue**: Redis 7
- **Validation**: Pydantic v2

### Frontend
- **Framework**: React 18 with TypeScript
- **Build Tool**: Vite
- **Styling**: Tailwind CSS
- **State Management**: Zustand
- **Data Fetching**: TanStack Query (React Query)
- **Forms**: React Hook Form with Zod validation
- **Charts**: Recharts
- **Routing**: React Router v6

### Infrastructure
- **Containerization**: Docker & Docker Compose
- **Development**: Hot reload for both frontend and backend
- **Production Ready**: Multi-stage Docker builds

## Project Structure

```
nexora-intelligence/
├── backend/
│   ├── app/
│   │   ├── api/v1/           # API route handlers
│   │   ├── core/             # Config, security, constants
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── services/         # Business logic
│   │   ├── db/               # Database session, base
│   │   └── main.py           # FastAPI application entry
│   ├── alembic/              # Database migrations
│   ├── tests/                # Test suite
│   ├── requirements.txt      # Python dependencies
│   ├── Dockerfile            # Backend container
│   └── alembic.ini           # Alembic configuration
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable UI components
│   │   ├── pages/            # Page components
│   │   ├── stores/           # Zustand stores
│   │   ├── lib/              # Utilities, API client
│   │   ├── types/            # TypeScript types
│   │   ├── styles/           # Global styles
│   │   ├── App.tsx           # Main app component
│   │   └── main.tsx          # Entry point
│   ├── package.json          # Node dependencies
│   ├── Dockerfile            # Frontend container
│   ├── vite.config.ts        # Vite configuration
│   ├── tailwind.config.js    # Tailwind configuration
│   └── tsconfig.json         # TypeScript configuration
├── docker-compose.yml        # Multi-container orchestration
└── README.md                 # This file
```

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Git

### Quick Start

1. **Clone the repository**
   ```bash
   git clone https://github.com/MOHAMED-EL-HADDIOUI/Nexora-Intelligence.git
   cd nexora-intelligence
   ```

2. **Create environment files**
   ```bash
   cp backend/.env.example backend/.env
   ```

3. **Start all services**
   ```bash
   docker-compose up -d
   ```

4. **Access the application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/api/v1/docs

### Development Mode

For development with hot reload:

```bash
# Start only databases
docker-compose up -d postgres redis

# Backend (in backend directory)
cd backend
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend (in frontend directory)
cd frontend
npm install
npm run dev
```

## Features Implemented (Phase 1)

### Authentication & Authorization
- User registration and login with JWT tokens
- Access token (30 min) + Refresh token (7 days) rotation
- HttpOnly secure cookies for refresh tokens
- Password hashing with bcrypt
- Role-based access control (User, Admin, Superuser)

### Multi-Tenant Workspaces
- Workspace creation with unique slugs
- Workspace membership with roles (Owner, Admin, Editor, Viewer)
- Workspace switching in UI
- Member management (invite, update role, remove)

### Data Models
- **Users**: Email, password, profile, roles
- **Workspaces**: Multi-tenant isolation with slugs
- **WorkspaceMembers**: Role-based permissions
- **DataConnections**: Pluggable connectors (PostgreSQL, MySQL, Snowflake, BigQuery, CSV, Excel, etc.)
- **DataTables/Columns**: Schema discovery and caching
- **Dashboards**: Grid-based layouts with widgets
- **Widgets**: Charts, tables, metrics, text, filters
- **QueryExecutions**: SQL query history and caching
- **NLQueryLogs**: Natural language query tracking

### API Endpoints (v1)
```
POST   /api/v1/auth/register          # Register new user
POST   /api/v1/auth/login             # Login
POST   /api/v1/auth/refresh           # Refresh access token
POST   /api/v1/auth/logout            # Logout
GET    /api/v1/auth/me                # Current user info

POST   /api/v1/workspaces             # Create workspace
GET    /api/v1/workspaces             # List user workspaces
GET    /api/v1/workspaces/{id}        # Get workspace
PATCH  /api/v1/workspaces/{id}        # Update workspace
DELETE /api/v1/workspaces/{id}        # Delete workspace
GET    /api/v1/workspaces/{id}/members # List members
POST   /api/v1/workspaces/{id}/members # Add member
PATCH  /api/v1/workspaces/{id}/members/{member_id} # Update member
DELETE /api/v1/workspaces/{id}/members/{member_id} # Remove member
```

### Frontend Pages
- **Login/Register**: Modern auth forms with validation
- **Dashboard List**: Grid/list view with search and filters
- **Dashboard View**: Widget grid layout
- **Data Connections**: Connection management with test functionality
- **Settings**: Profile, workspaces, security, notifications, appearance

## Database Migrations

```bash
# Create new migration
cd backend
alembic revision --autogenerate -m "Description of changes"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Environment Variables

### Backend (.env)
```env
APP_NAME=Nexora Intelligence
APP_VERSION=1.0.0
ENVIRONMENT=development
DEBUG=true

DATABASE_URL=postgresql+asyncpg://nexora:nexora_dev_password@localhost:5432/nexora
REDIS_URL=redis://localhost:6379/0

SECRET_KEY=your-secret-key-min-32-chars
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

FRONTEND_URL=http://localhost:3000
BACKEND_CORS_ORIGINS=["http://localhost:3000", "http://localhost:5173"]
```

### Frontend (.env)
```env
VITE_API_URL=http://localhost:8000/api/v1
```

## Testing

```bash
# Backend tests
cd backend
pytest -v

# Frontend tests
cd frontend
npm test
```

## API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8000/api/v1/docs
- **ReDoc**: http://localhost:8000/api/v1/redoc

## Next Steps (Phase 2+)

### Phase 2: Data Connectors
- [ ] PostgreSQL/MySQL connector with SSL
- [ ] CSV/Excel file upload with schema inference
- [ ] Google Sheets connector
- [ ] Connection testing and validation
- [ ] Schema discovery and caching

### Phase 3: AI Query Engine
- [ ] Natural language to SQL with Claude
- [ ] Schema-aware prompting
- [ ] SQL validation and sandboxing
- [ ] Query execution with timeout/row limits
- [ ] Chart type recommendation

### Phase 4: Dashboards & Narration
- [ ] Drag-and-drop dashboard builder
- [ ] Widget configuration panels
- [ ] AI narrative generation for charts
- [ ] Dashboard sharing and permissions

### Phase 5: Automation
- [ ] Scheduled reports with Celery Beat
- [ ] Email delivery with AI commentary
- [ ] Anomaly detection with statistical thresholds
- [ ] Alert notifications

### Phase 6: Polish & Deploy
- [ ] Error tracking (Sentry)
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Production Docker images
- [ ] Monitoring and logging
- [ ] Onboarding flow

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## License

MIT License - see LICENSE file for details.