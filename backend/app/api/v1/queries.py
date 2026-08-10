from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from uuid import UUID
from typing import List, Optional, Dict, Any
from datetime import datetime
import asyncio

from app.api.deps import get_db, get_current_active_user
from app.core.encryption import decrypt_value
from app.models.user import User
from app.models.data_connection import DataConnection, DataSourceType
from app.models.dashboard import QueryExecution
from app.schemas.data_connection import (
    QueryExecutionRequest,
    QueryExecutionResponse,
    DataPreviewRequest,
    DataPreviewResponse,
)

router = APIRouter(prefix="/queries", tags=["Queries"])


async def get_connection_with_access(
    connection_id: UUID, user: User, db: AsyncSession
) -> DataConnection:
    """Get data connection and verify user has access."""
    result = await db.execute(
        select(DataConnection).where(DataConnection.id == connection_id)
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Data connection not found"
        )

    # Check workspace membership
    from app.models.user import WorkspaceMember

    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == connection.workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this workspace",
        )

    return connection


def sanitize_query(query: str) -> str:
    """Delegate to the canonical sanitize_query in core.security."""
    from app.core.security import sanitize_query as _sanitize

    return _sanitize(query)


async def execute_postgresql_query(
    connection: DataConnection, query: str, limit: int = 1000, timeout: int = 30
) -> Dict[str, Any]:
    """Execute query against PostgreSQL."""
    import asyncpg

    conn = await asyncpg.connect(
        host=connection.host,
        port=connection.port or 5432,
        database=connection.database,
        user=connection.username,
        password=decrypt_value(connection.password),
        ssl=(
            connection.ssl_mode
            if connection.ssl_mode and connection.ssl_mode != "disable"
            else None
        ),
        command_timeout=timeout,
    )

    try:
        # Apply limit
        if "LIMIT" not in query.upper():
            query = f"{query} LIMIT {limit}"

        rows = await conn.fetch(query)
        columns = list(rows[0].keys()) if rows else []
        data = [list(row.values()) for row in rows]

        return {"columns": columns, "rows": data, "row_count": len(data)}
    finally:
        await conn.close()


async def execute_mysql_query(
    connection: DataConnection, query: str, limit: int = 1000, timeout: int = 30
) -> Dict[str, Any]:
    """Execute query against MySQL."""
    import aiomysql

    conn = await aiomysql.connect(
        host=connection.host,
        port=connection.port or 3306,
        db=connection.database,
        user=connection.username,
        password=decrypt_value(connection.password),
        connect_timeout=timeout,
    )

    try:
        if "LIMIT" not in query.upper():
            query = f"{query} LIMIT {limit}"

        async with conn.cursor() as cursor:
            await cursor.execute(query)
            columns = (
                [desc[0] for desc in cursor.description] if cursor.description else []
            )
            rows = await cursor.fetchall()
            data = [list(row) for row in rows]

        return {"columns": columns, "rows": data, "row_count": len(data)}
    finally:
        conn.close()


async def execute_file_query(
    connection: DataConnection, query: str, limit: int = 1000, timeout: int = 30
) -> Dict[str, Any]:
    """Execute query against CSV/Excel file using pandas."""
    import pandas as pd

    file_path = connection.file_path
    if not file_path:
        raise ValueError("File path not configured")

    # For file-based sources, we use pandas to query
    # This is a simplified implementation - in production you'd use DuckDB or similar
    if connection.source_type == DataSourceType.CSV:
        df = pd.read_csv(file_path)
    elif connection.source_type == DataSourceType.EXCEL:
        sheet = (
            connection.file_config.get("sheet_name", 0) if connection.file_config else 0
        )
        df = pd.read_excel(file_path, sheet_name=sheet)
    else:
        raise ValueError(f"Unsupported file type: {connection.source_type}")

    # Apply basic filtering if query contains WHERE-like conditions
    # This is a very simplified implementation
    # In production, you'd use a proper SQL engine like DuckDB

    if len(df) > limit:
        df = df.head(limit)

    columns = df.columns.tolist()
    data = df.values.tolist()

    return {"columns": columns, "rows": data, "row_count": len(data)}


@router.post("/execute", response_model=QueryExecutionResponse)
async def execute_query(
    request: QueryExecutionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Execute a SQL query against a data connection."""
    import time
    import uuid as uuid_lib

    start_time = time.time()
    execution_id = uuid_lib.uuid4()

    # Get connection
    connection = await get_connection_with_access(
        request.connection_id, current_user, db
    )

    # Sanitize query
    try:
        safe_query = sanitize_query(request.query)
    except ValueError as e:
        # Log failed execution
        execution = QueryExecution(
            id=execution_id,
            query_text=request.query,
            query_type="sql",
            status="failed",
            error_message=str(e),
            data_connection_id=connection.id,
            user_id=current_user.id,
            execution_time_ms=int((time.time() - start_time) * 1000),
        )
        db.add(execution)
        await db.commit()

        return QueryExecutionResponse(
            execution_id=execution_id,
            status="failed",
            columns=[],
            rows=[],
            row_count=0,
            execution_time_ms=int((time.time() - start_time) * 1000),
            error=str(e),
        )

    # Execute based on source type
    try:
        if connection.source_type == DataSourceType.POSTGRESQL:
            result = await execute_postgresql_query(
                connection, safe_query, request.limit, request.timeout
            )
        elif connection.source_type == DataSourceType.MYSQL:
            result = await execute_mysql_query(
                connection, safe_query, request.limit, request.timeout
            )
        elif connection.source_type in [DataSourceType.CSV, DataSourceType.EXCEL]:
            result = await execute_file_query(
                connection, safe_query, request.limit, request.timeout
            )
        else:
            raise ValueError(
                f"Query execution not implemented for {connection.source_type}"
            )

        execution_time_ms = int((time.time() - start_time) * 1000)

        # Log successful execution
        execution = QueryExecution(
            id=execution_id,
            query_text=request.query,
            query_type="sql",
            status="success",
            rows_returned=result["row_count"],
            execution_time_ms=execution_time_ms,
            data_connection_id=connection.id,
            user_id=current_user.id,
        )
        db.add(execution)
        await db.commit()

        return QueryExecutionResponse(
            execution_id=execution_id,
            status="success",
            columns=result["columns"],
            rows=result["rows"],
            row_count=result["row_count"],
            execution_time_ms=execution_time_ms,
            error=None,
        )

    except Exception as e:
        execution_time_ms = int((time.time() - start_time) * 1000)

        # Log failed execution
        execution = QueryExecution(
            id=execution_id,
            query_text=request.query,
            query_type="sql",
            status="failed",
            error_message=str(e),
            data_connection_id=connection.id,
            user_id=current_user.id,
            execution_time_ms=execution_time_ms,
        )
        db.add(execution)
        await db.commit()

        return QueryExecutionResponse(
            execution_id=execution_id,
            status="failed",
            columns=[],
            rows=[],
            row_count=0,
            execution_time_ms=execution_time_ms,
            error=str(e),
        )


@router.post("/preview", response_model=DataPreviewResponse)
async def preview_data(
    request: DataPreviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Preview data from a table."""
    connection = await get_connection_with_access(
        request.connection_id, current_user, db
    )

    # Build safe preview query
    schema_prefix = f"{request.schema_name}." if request.schema_name else ""
    table_name = request.table_name

    # Validate table name (alphanumeric + underscore)
    import re

    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", table_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid table name"
        )
    if request.schema_name and not re.match(
        r"^[a-zA-Z_][a-zA-Z0-9_]*$", request.schema_name
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid schema name"
        )

    # Safe by construction: table/schema names pass the regex guards above
    # (`^[a-zA-Z_][a-zA-Z0-9_]*$`), and limit/offset are Pydantic-bounded ints
    # (DataPreviewRequest: 1 <= limit <= 1000, offset >= 0).
    # nosemgrep: tainted-sql-string
    query = f"SELECT * FROM {schema_prefix}{table_name} LIMIT {request.limit} OFFSET {request.offset}"

    try:
        if connection.source_type == DataSourceType.POSTGRESQL:
            result = await execute_postgresql_query(connection, query, request.limit)
        elif connection.source_type == DataSourceType.MYSQL:
            result = await execute_mysql_query(connection, query, request.limit)
        else:
            raise ValueError(f"Preview not supported for {connection.source_type}")

        # Get column info
        columns = []
        for col_name in result["columns"]:
            columns.append(
                {
                    "name": col_name,
                    "data_type": "unknown",
                    "is_nullable": True,
                }
            )

        return DataPreviewResponse(
            columns=columns,
            rows=result["rows"],
            total_rows=result["row_count"],
            table_name=table_name,
            schema_name=request.schema_name,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to preview data: {str(e)}",
        )


@router.get("/executions", response_model=List[Dict[str, Any]])
async def get_query_history(
    connection_id: Optional[UUID] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get query execution history for current user."""
    query = select(QueryExecution).where(QueryExecution.user_id == current_user.id)

    if connection_id:
        query = query.where(QueryExecution.data_connection_id == connection_id)

    query = query.order_by(QueryExecution.created_at.desc()).limit(limit)

    result = await db.execute(query)
    executions = result.scalars().all()

    return [
        {
            "id": str(e.id),
            "query": (
                e.query_text[:200] + "..." if len(e.query_text) > 200 else e.query_text
            ),
            "status": e.status,
            "rows_returned": e.rows_returned,
            "execution_time_ms": e.execution_time_ms,
            "created_at": e.created_at.isoformat(),
            "error": e.error_message,
        }
        for e in executions
    ]
