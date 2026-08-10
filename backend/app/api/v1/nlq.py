"""Natural Language Query endpoints — the AI Query Engine.

Flow: question → schema-aware prompt → Claude generates SQL → sanitize →
execute → narrate → return {sql, results, narrative, chart_type}.
Every answer "shows its work".

SQL generation uses an agentic tool-use loop: Claude can request schema
metadata and run read-only test queries against the live connection before
committing to a final SQL statement.
"""

import asyncio
import time
import uuid as uuid_lib
from typing import Any, Callable, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.api.v1.queries import (
    execute_file_query,
    execute_mysql_query,
    execute_postgresql_query,
    get_connection_with_access,
    sanitize_query,
)
from app.models.dashboard import NLQueryLog, QueryExecution
from app.models.data_connection import DataSourceType
from app.models.user import User
from app.services.ai import AIService, AIServiceError, recommend_chart_type

router = APIRouter(prefix="/nlq", tags=["AI Query"])


class NLQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    connection_id: UUID
    limit: int = Field(default=1000, ge=1, le=10000)
    include_narrative: bool = True


class NLQueryResponse(BaseModel):
    execution_id: UUID
    question: str
    status: str  # success | failed | unanswerable
    sql: Optional[str] = None
    explanation: Optional[str] = None
    columns: List[str] = []
    rows: List[List[Any]] = []
    row_count: int = 0
    chart_type: str = "table"
    narrative: Optional[str] = None
    execution_time_ms: int = 0
    error: Optional[str] = None


class ChartExplainRequest(BaseModel):
    title: str
    chart_type: str
    columns: List[str]
    rows: List[List[Any]]


class ChartExplainResponse(BaseModel):
    narrative: str


_DIALECT_MAP = {
    DataSourceType.POSTGRESQL: "postgresql",
    DataSourceType.MYSQL: "mysql",
    DataSourceType.CSV: "duckdb sql",
    DataSourceType.EXCEL: "duckdb sql",
    DataSourceType.SNOWFLAKE: "snowflake sql",
    DataSourceType.BIGQUERY: "bigquery standard sql",
    DataSourceType.REDSHIFT: "redshift sql",
}


async def _load_schema(connection) -> Dict[str, Any]:
    """Return the cached schema for a connection (empty dict if none)."""
    return connection.schema_cache or {"tables": []}


def _make_sync_query_runner(connection) -> Callable[[str], Dict[str, Any]]:
    """Build a synchronous run_query callable for the agentic tool-use loop.

    The Anthropic SDK is synchronous, so the agentic loop runs in a worker
    thread (via ``asyncio.to_thread``). This bridge executes the async
    per-dialect query functions on a fresh event loop inside that thread.

    The returned callable never raises: failures (including unsupported source
    types) are surfaced to the model as ``{"columns": [], "rows": [], "error": ...}``
    so the agent can react and retry rather than crash the loop.
    """

    async def _run(sql: str) -> Dict[str, Any]:
        safe = sanitize_query(sql)  # defense-in-depth: only read-only SELECT
        if connection.source_type == DataSourceType.POSTGRESQL:
            return await execute_postgresql_query(
                connection, safe, limit=20, timeout=15
            )
        if connection.source_type == DataSourceType.MYSQL:
            return await execute_mysql_query(connection, safe, limit=20, timeout=15)
        if connection.source_type in (DataSourceType.CSV, DataSourceType.EXCEL):
            return await execute_file_query(connection, safe, limit=20, timeout=15)
        raise ValueError(f"Test queries not supported for {connection.source_type}")

    def run_query(sql: str) -> Dict[str, Any]:
        try:
            return asyncio.run(_run(sql))
        except Exception as e:
            return {"columns": [], "rows": [], "error": str(e)}

    return run_query


@router.post("/ask", response_model=NLQueryResponse)
async def ask_question(
    request: NLQueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Ask a natural-language question against a data connection."""
    start = time.time()
    execution_id = uuid_lib.uuid4()

    connection = await get_connection_with_access(
        request.connection_id, current_user, db
    )
    ai = AIService()

    # 1. Generate SQL via the agentic tool-use loop. The Anthropic SDK is
    # synchronous, so run it in a worker thread; the injected run_query bridge
    # spins up its own event loop for live test queries.
    try:
        schema = await _load_schema(connection)
        dialect = _DIALECT_MAP.get(connection.source_type, "postgresql")
        run_query = _make_sync_query_runner(connection)
        gen = await asyncio.to_thread(
            ai.generate_sql_agentic,
            request.question,
            schema,
            dialect,
            None,  # history
            run_query,
        )
    except AIServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)
        )

    sql = gen["sql"]
    if not sql:
        # Question unanswerable from schema
        log = NLQueryLog(
            id=execution_id,
            question=request.question,
            generated_sql=None,
            status="unanswerable",
            error_message=gen["explanation"],
            data_connection_id=connection.id,
            user_id=current_user.id,
        )
        db.add(log)
        await db.commit()
        return NLQueryResponse(
            execution_id=execution_id,
            question=request.question,
            status="unanswerable",
            explanation=gen["explanation"],
            execution_time_ms=int((time.time() - start) * 1000),
        )

    # 2. Sanitize (defense-in-depth: AI output is never trusted)
    try:
        safe_sql = sanitize_query(sql)
    except ValueError as e:
        log = NLQueryLog(
            id=execution_id,
            question=request.question,
            generated_sql=sql,
            status="failed",
            error_message=f"Generated SQL failed safety check: {e}",
            data_connection_id=connection.id,
            user_id=current_user.id,
        )
        db.add(log)
        await db.commit()
        return NLQueryResponse(
            execution_id=execution_id,
            question=request.question,
            status="failed",
            sql=sql,
            explanation=gen["explanation"],
            error=f"Generated SQL failed safety check: {e}",
            execution_time_ms=int((time.time() - start) * 1000),
        )

    # 3. Execute
    try:
        if connection.source_type == DataSourceType.POSTGRESQL:
            result = await execute_postgresql_query(connection, safe_sql, request.limit)
        elif connection.source_type == DataSourceType.MYSQL:
            result = await execute_mysql_query(connection, safe_sql, request.limit)
        elif connection.source_type in (DataSourceType.CSV, DataSourceType.EXCEL):
            result = await execute_file_query(connection, safe_sql, request.limit)
        else:
            raise ValueError(f"NLQ not supported for {connection.source_type}")
    except Exception as e:
        log = NLQueryLog(
            id=execution_id,
            question=request.question,
            generated_sql=safe_sql,
            status="failed",
            error_message=str(e),
            data_connection_id=connection.id,
            user_id=current_user.id,
        )
        db.add(log)
        await db.commit()
        return NLQueryResponse(
            execution_id=execution_id,
            question=request.question,
            status="failed",
            sql=safe_sql,
            explanation=gen["explanation"],
            error=str(e),
            execution_time_ms=int((time.time() - start) * 1000),
        )

    # 4. Chart recommendation (deterministic, with AI suggestion as fallback)
    chart_type = recommend_chart_type(result["columns"], result["rows"])
    if chart_type == "table" and gen.get("chart_type") in (
        "bar",
        "line",
        "pie",
        "scatter",
        "metric",
    ):
        chart_type = gen["chart_type"]

    # 5. Narrative
    narrative = None
    if request.include_narrative:
        try:
            narrative = ai.narrate_results(
                request.question, safe_sql, result["columns"], result["rows"]
            )
        except AIServiceError:
            narrative = None  # narrative is best-effort

    elapsed = int((time.time() - start) * 1000)

    # 6. Log both NLQueryLog and QueryExecution
    db.add(
        NLQueryLog(
            id=execution_id,
            question=request.question,
            generated_sql=safe_sql,
            status="success",
            data_connection_id=connection.id,
            user_id=current_user.id,
        )
    )
    db.add(
        QueryExecution(
            id=uuid_lib.uuid4(),
            query_text=safe_sql,
            query_type="nlq",
            status="success",
            rows_returned=result["row_count"],
            execution_time_ms=elapsed,
            data_connection_id=connection.id,
            user_id=current_user.id,
        )
    )
    await db.commit()

    return NLQueryResponse(
        execution_id=execution_id,
        question=request.question,
        status="success",
        sql=safe_sql,
        explanation=gen["explanation"],
        columns=result["columns"],
        rows=result["rows"],
        row_count=result["row_count"],
        chart_type=chart_type,
        narrative=narrative,
        execution_time_ms=elapsed,
    )


@router.post("/explain-chart", response_model=ChartExplainResponse)
async def explain_chart(
    request: ChartExplainRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Generate an AI narrative explaining a chart widget."""
    ai = AIService()
    try:
        narrative = ai.explain_chart(
            request.title, request.chart_type, request.columns, request.rows
        )
    except AIServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)
        )
    return ChartExplainResponse(narrative=narrative)
