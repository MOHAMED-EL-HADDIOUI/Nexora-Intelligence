from fastapi import APIRouter

from app.api.v1 import auth, dashboards, data_connections, queries

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(
    data_connections.router, prefix="/data-connections", tags=["data-connections"]
)
api_router.include_router(dashboards.router, prefix="/dashboards", tags=["dashboards"])
api_router.include_router(queries.router, prefix="/queries", tags=["queries"])
