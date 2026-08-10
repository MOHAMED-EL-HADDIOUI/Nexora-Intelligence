# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Nexora Intelligence is an AI-Powered Business Intelligence platform built with a modern tech stack:

- **Backend**: FastAPI (Python 3.11+), PostgreSQL 15 with asyncpg, SQLAlchemy 2.0 (async), Alembic migrations
- **Frontend**: React 18 + TypeScript, Vite, Tailwind CSS, Zustand, TanStack Query, React Router v6
- **Auth**: JWT with refresh tokens (HttpOnly cookies), bcrypt password hashing
- **Infrastructure**: Docker Compose with hot reload for development

## Common Development Commands

### Docker (Production-like)
```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f backend
docker-compose logs -f frontend

# Stop services
docker-compose down
```

### Backend Development (Local)
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend Development (Local)
```bash
cd frontend
npm install
npm run dev
```

### Database Migrations
```bash
cd backend
# Create migration
alembic revision --autogenerate -m "Description of changes"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

### Testing
```bash
# Backend
cd backend && pytest -v

# Run specific test files
cd backend && pytest tests/connectors/test_snowflake.py -v
cd backend && pytest tests/api/test_data_connections_upload.py -v

# Frontend
cd frontend && npm test

# Run specific test files
cd frontend && npm test src/pages/__tests__/FileUploadField.test.tsx
cd frontend && npm test src/pages/__tests__/DataConnectionsPage.test.tsx
```

### Linting & Formatting
```bash
# Backend
cd backend && black . && isort . && flake8 && mypy .

# Frontend
cd frontend && npm run lint
```

## File Upload Configuration

### Environment Variables

```env
# File upload settings
UPLOAD_DIR=uploads/data-connections  # Directory to store uploaded files
MAX_UPLOAD_SIZE=10485760            # Max file size in bytes (10MB)
```

### Supported File Formats

| Format | Extensions | MIME Types |
|--------|------------|-------------|
| CSV    | .csv       | text/csv    |
| Excel  | .xlsx, .xls | application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, application/vnd.ms-excel |

### Upload API

```http
POST /api/v1/data-connections/upload
Content-Type: multipart/form-data

Request body:
- name: string (connection name)
- file_type: string ("csv" or "excel")
- file: binary (the file to upload)

Response (201 Created):
{
  "id": "string",
  "name": "string",
  "source_type": "csv" | "excel",
  "file_path": "string",
  "file_config": {
    "header": boolean,
    "original_filename": "string",
    "size": number,
    "checksum": "string"
  },
  "owner_id": "string",
  "workspace_id": "string",
  "is_active": boolean,
  "last_test_status": "string" | null,
  "last_test_error": "string" | null
}
```

### Storage Architecture

The backend uses a storage abstraction layer with two implementations:

1. **LocalStorageService** (default) - Stores files on the local filesystem under `UPLOAD_DIR`
2. **S3StorageService** (placeholder) - Future support for S3-compatible storage

Files are stored with unique names to prevent conflicts and path traversal attacks. Each file gets a checksum for integrity verification.

### Security Considerations

- File size validation (configurable via `MAX_UPLOAD_SIZE`)
- File extension validation
- MIME type validation
- Executable file rejection
- Path traversal prevention
- CSRF protection
- Authentication required
- Unique filename generation
- Checksum verification

## Architecture

### Backend Structure
```
backend/
├── app/
│   ├── api/v1/           # API route handlers (auth, workspaces, dashboards, queries, data_connections)
│   ├── core/             # Config, security, constants
│   ├── models/           # SQLAlchemy models
│   ├── schemas/          # Pydantic schemas
│   ├── services/         # Business logic (connectors, data_connections)
│   ├── db/               # Database session, base
│   └── main.py           # FastAPI application entry
├── alembic/              # Database migrations
├── tests/                # Test suite
├── requirements.txt      # Python dependencies
└── alembic.ini           # Alembic configuration
```

### Frontend Structure
```
frontend/
├── src/
│   ├── components/       # Reusable UI components
│   ├── pages/            # Page components
│   ├── stores/           # Zustand stores (authStore, workspaceStore)
│   ├── lib/              # Utilities, API client
│   ├── types/            # TypeScript types
│   ├── styles/           # Global styles
│   ├── App.tsx           # Main app component with routing
│   └── main.tsx          # Entry point
├── package.json
├── vite.config.ts
├── tailwind.config.js
└── tsconfig.json
```

### Key Models (from `backend/app/models/`)

- **User**: Email, hashed_password, full_name, is_active, is_superuser, role (USER/ADMIN/SUPERUSER)
- **Workspace**: Multi-tenant isolation with slugs, owner_id, settings (JSON)
- **WorkspaceMember**: Role-based permissions (OWNER/ADMIN/EDITOR/VIEWER)
- **DataConnection**: Pluggable connectors (PostgreSQL, MySQL, CSV, Excel, Snowflake, BigQuery, etc.)
- **DataTable/DataColumn**: Schema discovery and caching
- **Dashboard/Widget**: Grid-based layouts with widgets (charts, tables, metrics, text, filters)
- **QueryExecution**: SQL query history and caching
- **NLQueryLog**: Natural language query tracking
- **RefreshToken**: JWT token management with revocation

### Auth System
- JWT access tokens (30 min expiry) + refresh tokens (7 days)
- Refresh tokens stored in HttpOnly cookies AND database (for revocation)
- Token rotation on refresh
- Role-based access: User/Admin/Superuser at system level; Owner/Admin/Editor/Viewer at workspace level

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

### Data Connectors
Connectors in `backend/app/services/connectors.py`:
- **PostgreSQLConnector**: SSL support, schema introspection
- **MySQLConnector**: SSL support, schema introspection
- **CSVConnector**: DuckDB-based, auto-infers schema
- **ExcelConnector**: DuckDB-based, multi-sheet support
- Factory function: `get_connector(source_type, config)`

### Frontend State Management
- **authStore**: User, tokens, auth status, login/register/logout
- **workspaceStore**: Workspaces, current workspace, members
- Both use Zustand with persist middleware (localStorage)

### Frontend Routing
- Public: `/login`, `/register`
- Protected: `/dashboards`, `/dashboards/:id`, `/connections`, `/settings`
- Protected routes wrapped in `ProtectedRoute` component that checks auth
- Workspace selector provides current workspace context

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

## Important Implementation Details

1. **Database**: Uses async SQLAlchemy with asyncpg. Migrations via Alembic.
2. **Auth Dependencies**: `get_current_user`, `get_current_active_user`, `get_current_superuser`, `get_workspace_member`, `get_workspace_admin`, `get_workspace_owner` in `backend/app/api/deps.py`
3. **Security**: Password hashing with bcrypt, JWT with HS256, read-only SQL query validation in connectors
4. **CORS**: Configured for localhost:3000 and localhost:5173
5. **API Client**: `frontend/src/lib/api.ts` with automatic token refresh on 401
6. **TypeScript**: Strict mode enabled, path aliases (`@/*` → `src/*`)

## Next Development Phases

See README.md for detailed roadmap:
- Phase 2: Data Connectors (PostgreSQL/MySQL SSL, CSV/Excel upload, Google Sheets)
- Phase 3: AI Query Engine (NL to SQL with Claude, schema-aware prompting)
- Phase 4: Dashboards & Narration (drag-drop builder, AI narratives)
- Phase 5: Automation (scheduled reports, anomaly detection)
- Phase 6: Polish & Deploy (Sentry, CI/CD, monitoring)