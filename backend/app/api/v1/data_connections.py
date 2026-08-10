from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Query,
    File,
    UploadFile,
    Form,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import List, Optional
from datetime import datetime
import time
import os
import tempfile
import uuid

from app.api.deps import get_db, get_current_active_user
from app.core.encryption import encrypt_value
from app.models.user import User, Workspace, WorkspaceMember
from app.models.data_connection import DataConnection, DataSourceType
from app.schemas.data_connection import (
    DataConnectionCreate,
    DataConnectionUpdate,
    DataConnectionResponse,
    DataConnectionListResponse,
    DataConnectionTestRequest,
    DataConnectionTestResponse,
    DataSchemaResponse,
    DataTableSchema,
    DataColumnSchema,
    QueryExecutionRequest,
    QueryExecutionResponse,
    DataPreviewRequest,
    DataPreviewResponse,
)
from app.services.data_connections import DataConnectionService, QueryExecutionService

router = APIRouter(prefix="/data-connections", tags=["Data Connections"])


async def get_workspace_member(
    workspace_id: UUID, user: User, db: AsyncSession, required_roles: List[str] = None
) -> WorkspaceMember:
    """Get workspace membership for user with optional role check."""
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this workspace",
        )

    if required_roles and member.role not in required_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions. Required roles: {required_roles}",
        )

    return member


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

    await get_workspace_member(connection.workspace_id, user, db)
    return connection


async def get_connection_with_write_access(
    connection_id: UUID, user: User, db: AsyncSession
) -> DataConnection:
    """Get data connection and verify user has write access."""
    connection = await get_connection_with_access(connection_id, user, db)
    await get_workspace_member(
        connection.workspace_id, user, db, required_roles=["owner", "admin"]
    )
    return connection


@router.post(
    "", response_model=DataConnectionResponse, status_code=status.HTTP_201_CREATED
)
async def create_data_connection(
    connection_data: DataConnectionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new data connection."""
    result = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.user_id == current_user.id)
    )
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User must be part of a workspace",
        )

    connection = DataConnection(
        name=connection_data.name,
        source_type=connection_data.type,
        host=connection_data.config.get("host"),
        port=connection_data.config.get("port"),
        database=connection_data.config.get("database"),
        username=connection_data.config.get("username"),
        password=encrypt_value(connection_data.config.get("password")),
        file_path=connection_data.config.get("file_path"),
        file_config=connection_data.config.get("file_config"),
        api_base_url=connection_data.config.get("api_base_url"),
        api_headers=connection_data.config.get("api_headers"),
        api_auth=connection_data.config.get("api_auth"),
        ssl_mode=connection_data.config.get("ssl_mode"),
        connection_options=connection_data.config.get("connection_options"),
        owner_id=current_user.id,
        workspace_id=member.workspace_id,
    )
    db.add(connection)
    await db.commit()
    await db.refresh(connection)

    return connection


@router.get("", response_model=DataConnectionListResponse)
async def list_data_connections(
    workspace_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List data connections for user's workspaces."""
    result = await db.execute(
        select(WorkspaceMember.workspace_id).where(
            WorkspaceMember.user_id == current_user.id
        )
    )
    workspace_ids = [row[0] for row in result.all()]

    if workspace_id and workspace_id not in workspace_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this workspace",
        )

    query = select(DataConnection).where(
        DataConnection.workspace_id.in_(workspace_ids), DataConnection.is_active == True
    )

    if workspace_id:
        query = query.where(DataConnection.workspace_id == workspace_id)

    result = await db.execute(query.order_by(DataConnection.created_at.desc()))
    connections = result.scalars().all()

    return DataConnectionListResponse(connections=connections, total=len(connections))


@router.get("/{connection_id}", response_model=DataConnectionResponse)
async def get_data_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific data connection."""
    connection = await get_connection_with_access(connection_id, current_user, db)
    return connection


@router.put("/{connection_id}", response_model=DataConnectionResponse)
async def update_data_connection(
    connection_id: UUID,
    connection_data: DataConnectionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a data connection."""
    connection = await get_connection_with_write_access(connection_id, current_user, db)

    if connection_data.name is not None:
        connection.name = connection_data.name
    if connection_data.config is not None:
        config = connection_data.config
        connection.host = config.get("host", connection.host)
        connection.port = config.get("port", connection.port)
        connection.database = config.get("database", connection.database)
        connection.username = config.get("username", connection.username)
        if "password" in config:
            connection.password = encrypt_value(config["password"])
        connection.file_path = config.get("file_path", connection.file_path)
        connection.file_config = config.get("file_config", connection.file_config)
        connection.api_base_url = config.get("api_base_url", connection.api_base_url)
        connection.api_headers = config.get("api_headers", connection.api_headers)
        connection.api_auth = config.get("api_auth", connection.api_auth)
        connection.ssl_mode = config.get("ssl_mode", connection.ssl_mode)
        connection.connection_options = config.get(
            "connection_options", connection.connection_options
        )
    if connection_data.is_active is not None:
        connection.is_active = connection_data.is_active

    connection.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(connection)

    return connection


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_data_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a data connection."""
    connection = await get_connection_with_write_access(connection_id, current_user, db)

    connection.is_active = False
    await db.commit()


@router.post("/{connection_id}/test", response_model=DataConnectionTestResponse)
async def test_data_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Test a data connection."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = DataConnectionService(db)
    result = await service.test_connection(connection)
    return DataConnectionTestResponse(**result)


@router.post("/{connection_id}/schema", response_model=DataSchemaResponse)
async def discover_schema(
    connection_id: UUID,
    schema: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Discover and cache schema for a data connection."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = DataConnectionService(db)
    schema_data = await service.discover_schema(connection, schema)
    return DataSchemaResponse(
        connection_id=connection.id,
        connection_name=connection.name,
        schemas=schema_data["schemas"],
        tables=schema_data["tables"],
    )


@router.get("/{connection_id}/schema", response_model=DataSchemaResponse)
async def get_cached_schema(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get cached schema for a data connection."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = DataConnectionService(db)
    schema_data = await service.get_cached_schema(connection)

    if not schema_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schema not cached. Run schema discovery first.",
        )

    return DataSchemaResponse(
        connection_id=connection.id,
        connection_name=connection.name,
        schemas=schema_data["schemas"],
        tables=schema_data["tables"],
    )


@router.get("/{connection_id}/tables")
async def get_tables(
    connection_id: UUID,
    schema: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get tables from database cache."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = DataConnectionService(db)
    tables = await service.get_tables_from_db(connection.id, schema)

    return {
        "tables": [
            {
                "id": str(t.id),
                "name": t.name,
                "schema_name": t.schema_name,
                "display_name": t.display_name,
                "table_type": t.table_type,
                "row_count": t.row_count,
            }
            for t in tables
        ]
    }


@router.get("/{connection_id}/tables/{table_id}/columns")
async def get_table_columns(
    connection_id: UUID,
    table_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get columns for a table from database cache."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = DataConnectionService(db)
    columns = await service.get_columns_from_db(table_id)

    return {
        "columns": [
            {
                "id": str(c.id),
                "name": c.name,
                "display_name": c.display_name,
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
            for c in columns
        ]
    }


@router.post("/{connection_id}/query", response_model=QueryExecutionResponse)
async def execute_query(
    connection_id: UUID,
    request: QueryExecutionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Execute a SQL query on a data connection."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = QueryExecutionService(db)
    result = await service.execute(
        connection=connection,
        query=request.query,
        user_id=current_user.id,
        query_type="sql",
        limit=request.limit,
        timeout=request.timeout,
    )
    return QueryExecutionResponse(**result)


@router.post("/{connection_id}/preview", response_model=DataPreviewResponse)
async def preview_table(
    connection_id: UUID,
    request: DataPreviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Preview data from a table."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = DataConnectionService(db)
    result = await service.preview_table(
        connection=connection,
        table_name=request.table_name,
        schema=request.schema_name,
        limit=request.limit,
        offset=request.offset,
    )

    # Convert columns to schema format
    columns = []
    for col_name in result["columns"]:
        columns.append(
            DataColumnSchema(
                name=col_name,
                data_type="unknown",
                is_nullable=True,
                is_primary_key=False,
                is_foreign_key=False,
            )
        )

    return DataPreviewResponse(
        columns=columns,
        rows=result["rows"],
        total_rows=result["row_count"],
        table_name=request.table_name,
        schema_name=request.schema_name,
    )


# File upload endpoint for CSV/Excel files
@router.post(
    "/upload",
    response_model=DataConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file_connection(
    name: str = Form(...),
    file_type: str = Form(...),  # "csv" or "excel"
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Upload a CSV or Excel file and create a data connection."""
    # Validate file type
    if file_type.lower() not in ["csv", "excel"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="file_type must be 'csv' or 'excel'",
        )

    # Validate file extension
    allowed_extensions = {".csv"} if file_type.lower() == "csv" else {".xlsx", ".xls"}
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file extension for {file_type}. Expected: {', '.join(allowed_extensions)}",
        )

    # Get user's workspace
    result = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.user_id == current_user.id)
    )
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User must be part of a workspace",
        )

    # Save file temporarily
    from app.services.storage import LocalStorageService

    # Initialize storage service
    storage_service = LocalStorageService(
        upload_dir=os.getenv("UPLOAD_DIR", "uploads/data-connections"),
        max_size=int(os.getenv("MAX_UPLOAD_SIZE", "10485760")),  # 10MB default
    )

    try:
        # Save file using storage service
        file_metadata = await storage_service.save_file(file, file.filename)

        # Create connection config
        connection = DataConnection(
            name=name,
            source_type=DataSourceType(file_type.lower()),
            file_path=file_metadata["path"],
            file_config={
                "header": True,
                "original_filename": file_metadata["original_filename"],
                "size": file_metadata["size"],
                "checksum": file_metadata["checksum"],
            },
            owner_id=current_user.id,
            workspace_id=member.workspace_id,
        )
        db.add(connection)
        await db.commit()
        await db.refresh(connection)

        # Test the connection by discovering schema
        service = DataConnectionService(db)
        try:
            await service.discover_schema(connection)
        except Exception as e:
            # Don't fail if schema discovery fails, but log it
            connection.last_tested_status = "failed"
            connection.last_tested_error = f"Schema discovery failed: {str(e)}"
            await db.commit()

        return connection
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload file: {str(e)}",
        )


@router.get("/{connection_id}/executions")
async def get_execution_history(
    connection_id: UUID,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get query execution history for a connection."""
    connection = await get_connection_with_access(connection_id, current_user, db)

    service = QueryExecutionService(db)
    executions = await service.get_execution_history(
        user_id=current_user.id, connection_id=connection.id, limit=limit
    )

    return {"executions": executions}
