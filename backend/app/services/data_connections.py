import asyncio
import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value
from app.models.data_connection import (
    DataColumn,
    DataConnection,
    DataSourceType,
    DataTable,
)
from app.services.connectors import ConnectionConfig, get_connector


class DataConnectionService:
    """Service for managing data connections and schema operations."""

    def __init__(self, db: AsyncSession):
        self.db = db

    def _config_to_connection_config(
        self, connection: DataConnection
    ) -> ConnectionConfig:
        """Convert DataConnection model to ConnectionConfig."""
        return ConnectionConfig(
            host=connection.host,
            port=connection.port,
            database=connection.database,
            username=connection.username,
            password=decrypt_value(connection.password),
            file_path=connection.file_path,
            file_config=connection.file_config,
            api_base_url=connection.api_base_url,
            api_headers=connection.api_headers,
            api_auth=connection.api_auth,
            ssl_mode=connection.ssl_mode,
            connection_options=connection.connection_options,
        )

    def _get_connector(self, connection: DataConnection):
        """Get connector instance for a data connection."""
        config = self._config_to_connection_config(connection)
        return get_connector(connection.source_type.value, config)

    async def test_connection(self, connection: DataConnection) -> Dict[str, Any]:
        """Test a data connection."""
        connector = self._get_connector(connection)
        try:
            result = connector.test_connection()
            # Update connection with test results
            connection.last_tested_at = datetime.utcnow()
            connection.last_test_status = "success" if result["success"] else "failed"
            connection.last_test_error = (
                None if result["success"] else result.get("message")
            )
            await self.db.commit()
            return result
        except Exception as e:
            connection.last_tested_at = datetime.utcnow()
            connection.last_test_status = "failed"
            connection.last_test_error = str(e)
            await self.db.commit()
            return {"success": False, "message": str(e), "latency_ms": 0}
        finally:
            connector.close()

    async def discover_schema(
        self, connection: DataConnection, schema: Optional[str] = None
    ) -> Dict[str, Any]:
        """Discover and cache schema for a connection."""
        connector = self._get_connector(connection)
        try:
            schemas = connector.get_schemas()
            tables = connector.get_tables(schema)

            # Convert to serializable format
            schema_data = {
                "schemas": schemas,
                "tables": [
                    {
                        "name": t.name,
                        "schema_name": t.schema_name,
                        "table_type": t.table_type,
                        "row_count": t.row_count,
                        "columns": [
                            {
                                "name": c.name,
                                "data_type": c.data_type,
                                "is_nullable": c.is_nullable,
                                "is_primary_key": c.is_primary_key,
                                "is_foreign_key": c.is_foreign_key,
                                "ordinal_position": c.ordinal_position,
                                "character_maximum_length": c.character_maximum_length,
                                "numeric_precision": c.numeric_precision,
                                "numeric_scale": c.numeric_scale,
                                "default_value": c.default_value,
                                "sample_values": c.sample_values,
                            }
                            for c in t.columns
                        ],
                    }
                    for t in tables
                ],
            }

            # Cache schema
            connection.schema_cache = schema_data
            connection.schema_cached_at = datetime.utcnow()
            await self.db.commit()

            # Also store tables in database for faster access
            await self._sync_tables_to_db(connection, tables)

            return schema_data
        except Exception as e:
            raise Exception(f"Schema discovery failed: {str(e)}")
        finally:
            connector.close()

    async def _sync_tables_to_db(self, connection: DataConnection, tables: List):
        """Sync discovered tables to database."""
        for table_info in tables:
            # Check if table exists
            result = await self.db.execute(
                select(DataTable).where(
                    DataTable.connection_id == connection.id,
                    DataTable.name == table_info.name,
                    DataTable.schema_name == table_info.schema_name,
                )
            )
            table = result.scalar_one_or_none()

            if not table:
                table = DataTable(
                    connection_id=connection.id,
                    name=table_info.name,
                    schema_name=table_info.schema_name,
                    display_name=table_info.name,
                    table_type=table_info.table_type,
                    row_count=table_info.row_count,
                )
                self.db.add(table)
                await self.db.flush()
            else:
                table.table_type = table_info.table_type
                table.row_count = table_info.row_count
                table.updated_at = datetime.utcnow()

            # Sync columns
            await self._sync_columns_to_db(table, table_info.columns)

        await self.db.commit()

    async def _sync_columns_to_db(self, table: DataTable, columns: List):
        """Sync columns for a table."""
        for col_info in columns:
            result = await self.db.execute(
                select(DataColumn).where(
                    DataColumn.table_id == table.id, DataColumn.name == col_info.name
                )
            )
            column = result.scalar_one_or_none()

            if not column:
                column = DataColumn(
                    table_id=table.id,
                    name=col_info.name,
                    display_name=col_info.name,
                    data_type=col_info.data_type,
                    is_nullable=col_info.is_nullable,
                    is_primary_key=col_info.is_primary_key,
                    is_foreign_key=col_info.is_foreign_key,
                    ordinal_position=col_info.ordinal_position,
                    character_maximum_length=col_info.character_maximum_length,
                    numeric_precision=col_info.numeric_precision,
                    numeric_scale=col_info.numeric_scale,
                    default_value=col_info.default_value,
                    sample_values=col_info.sample_values,
                )
                self.db.add(column)
            else:
                column.data_type = col_info.data_type
                column.is_nullable = col_info.is_nullable
                column.is_primary_key = col_info.is_primary_key
                column.is_foreign_key = col_info.is_foreign_key
                column.ordinal_position = col_info.ordinal_position
                column.character_maximum_length = col_info.character_maximum_length
                column.numeric_precision = col_info.numeric_precision
                column.numeric_scale = col_info.numeric_scale
                column.default_value = col_info.default_value
                column.sample_values = col_info.sample_values
                column.updated_at = datetime.utcnow()

    async def execute_query(
        self,
        connection: DataConnection,
        query: str,
        limit: int = 1000,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        """Execute a query on a data connection."""
        connector = self._get_connector(connection)
        try:
            result = connector.execute_query(query, limit=limit, timeout=timeout)
            return result
        except Exception as e:
            raise Exception(f"Query execution failed: {str(e)}")
        finally:
            connector.close()

    async def preview_table(
        self,
        connection: DataConnection,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """Preview table data."""
        connector = self._get_connector(connection)
        try:
            result = connector.preview_table(table_name, schema, limit, offset)
            return result
        except Exception as e:
            raise Exception(f"Table preview failed: {str(e)}")
        finally:
            connector.close()

    async def get_cached_schema(
        self, connection: DataConnection
    ) -> Optional[Dict[str, Any]]:
        """Get cached schema if available."""
        if connection.schema_cache and connection.schema_cached_at:
            return connection.schema_cache
        return None

    async def get_tables_from_db(
        self, connection_id: UUID, schema: Optional[str] = None
    ) -> List[DataTable]:
        """Get tables from database cache."""
        query = select(DataTable).where(DataTable.connection_id == connection_id)
        if schema:
            query = query.where(DataTable.schema_name == schema)
        result = await self.db.execute(query.order_by(DataTable.name))
        return result.scalars().all()

    async def get_columns_from_db(self, table_id: UUID) -> List[DataColumn]:
        """Get columns from database cache."""
        result = await self.db.execute(
            select(DataColumn)
            .where(DataColumn.table_id == table_id)
            .order_by(DataColumn.ordinal_position)
        )
        return result.scalars().all()


class QueryExecutionService:
    """Service for executing and logging queries."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.connection_service = DataConnectionService(db)

    async def execute(
        self,
        connection: DataConnection,
        query: str,
        user_id: UUID,
        widget_id: Optional[UUID] = None,
        query_type: str = "sql",
        limit: int = 1000,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        """Execute a query and log the execution."""
        import time
        import uuid

        from app.models.dashboard import QueryExecution

        execution_id = uuid.uuid4()
        start_time = time.time()

        execution = QueryExecution(
            id=execution_id,
            query_text=query,
            query_type=query_type,
            status="pending",
            data_connection_id=connection.id,
            user_id=user_id,
            widget_id=widget_id,
        )
        self.db.add(execution)
        await self.db.commit()

        try:
            execution.status = "running"
            await self.db.commit()

            result = await self.connection_service.execute_query(
                connection, query, limit, timeout
            )

            execution_time_ms = int((time.time() - start_time) * 1000)
            execution.status = "success"
            execution.rows_returned = result["row_count"]
            execution.execution_time_ms = execution_time_ms
            await self.db.commit()

            return {
                "execution_id": str(execution_id),
                "status": "success",
                "columns": result["columns"],
                "rows": result["rows"],
                "row_count": result["row_count"],
                "execution_time_ms": execution_time_ms,
                "error": None,
            }
        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            execution.status = "failed"
            execution.error_message = str(e)
            execution.execution_time_ms = execution_time_ms
            await self.db.commit()

            return {
                "execution_id": str(execution_id),
                "status": "failed",
                "columns": [],
                "rows": [],
                "row_count": 0,
                "execution_time_ms": execution_time_ms,
                "error": str(e),
            }

    async def get_execution_history(
        self, user_id: UUID, connection_id: Optional[UUID] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get query execution history for a user."""
        from app.models.dashboard import QueryExecution

        query = select(QueryExecution).where(QueryExecution.user_id == user_id)
        if connection_id:
            query = query.where(QueryExecution.data_connection_id == connection_id)
        query = query.order_by(QueryExecution.created_at.desc()).limit(limit)

        result = await self.db.execute(query)
        executions = result.scalars().all()

        return [
            {
                "id": str(e.id),
                "query": (
                    e.query_text[:200] + "..."
                    if len(e.query_text) > 200
                    else e.query_text
                ),
                "status": e.status,
                "rows_returned": e.rows_returned,
                "execution_time_ms": e.execution_time_ms,
                "created_at": e.created_at.isoformat(),
                "error": e.error_message,
            }
            for e in executions
        ]
