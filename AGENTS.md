# AGENTS.md

## Quick Start

**Docker (full stack):**
```bash
docker-compose up -d
# Backend: http://localhost:8000, Frontend: http://localhost:3000
```

**Local dev (backend):**
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Local dev (frontend):**
```bash
cd frontend
npm install
npm run dev   # http://localhost:5173, proxies to backend on :8000
```

## Verification Order

After making changes, run in this order:

```bash
cd backend && black . && isort . && flake8 && mypy .
cd frontend && npm run lint
cd backend && pytest -v
cd frontend && npm test
```

**Run a single test:**
```bash
cd backend && pytest tests/connectors/test_snowflake.py -v
cd frontend && npm test src/pages/__tests__/FileUploadField.test.tsx
```

## Architecture Gotchas

- **Two apps, one repo**: `backend/` (FastAPI) and `frontend/` (React+Vite). No monorepo tooling — just two independent projects side by side.
- **Docker runs migrations automatically** on startup (`alembic upgrade head` in the backend entrypoint). If you're running locally without Docker, you must run it manually first.
- **Auth deps live in `backend/app/api/deps.py`**: `get_current_user`, `get_workspace_member`, `get_workspace_admin`, `get_workspace_owner`. These are the guards for every endpoint.
- **Connectors use DuckDB** for CSV/Excel, not raw pandas. Factory: `get_connector(source_type, config)` in `backend/app/services/connectors.py`.
- **Frontend path alias**: `@/*` maps to `src/*` (tsconfig paths). Use it for imports.
- **API client auto-refreshes tokens** on 401 in `frontend/src/lib/api.ts` — don't add manual refresh logic.
- **CORS origins**: `localhost:3000` and `localhost:5173`. Don't add others without updating the backend config.

## Database

- PostgreSQL 15, async via `asyncpg`. All SQLAlchemy usage is async.
- Redis 7 for caching/queues (included in docker-compose).
- Create migrations: `cd backend && alembic revision --autogenerate -m "Description"`

## File Upload

- Stored in `uploads/data-connections` (configurable via `UPLOAD_DIR`).
- Max 10MB (`MAX_UPLOAD_SIZE=10485760`).
- CSV and Excel only. Executables rejected. Files get unique names + checksums.
