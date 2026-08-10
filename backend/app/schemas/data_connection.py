from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from app.models.data_connection import DataSourceType


# Data Connection Schemas
class DataConnectionBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    type: DataSourceType
    config: Dict[str, Any] = Field(
        ..., description="Connection configuration (host, port, database, etc.)"
    )


class DataConnectionCreate(DataConnectionBase):
    pass


class DataConnectionUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class DataConnectionTestRequest(BaseModel):
    config: Dict[str, Any]


class DataConnectionTestResponse(BaseModel):
    success: bool
    message: str
    latency_ms: Optional[int] = None


class DataConnectionInDB(DataConnectionBase):
    id: UUID
    workspace_id: UUID
    type: DataSourceType = Field(alias="source_type")
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_tested_at: Optional[datetime] = None
    last_test_status: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class DataConnectionResponse(DataConnectionInDB):
    # Don't expose sensitive config fields
    config: Dict[str, Any] = Field(default_factory=dict)

    def model_post_init(self, __context):
        # Mask sensitive fields in config
        sensitive_keys = ["password", "secret", "key", "token"]
        masked_config = {}
        for k, v in self.config.items():
            if any(s in k.lower() for s in sensitive_keys):
                masked_config[k] = "***"
            else:
                masked_config[k] = v
        self.config = masked_config


class DataConnectionListResponse(BaseModel):
    connections: List[DataConnectionResponse]
    total: int


# Schema Discovery Schemas
class DataColumnSchema(BaseModel):
    name: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    data_type: str
    is_nullable: bool
    is_primary_key: bool
    is_foreign_key: bool
    ordinal_position: Optional[int] = None
    character_maximum_length: Optional[int] = None
    numeric_precision: Optional[int] = None
    numeric_scale: Optional[int] = None
    default_value: Optional[str] = None
    sample_values: Optional[List[Any]] = None


class DataTableSchema(BaseModel):
    name: str
    schema_name: Optional[str] = None
    type: str  # table, view, materialized_view
    row_count: Optional[int] = None
    columns: List[DataColumnSchema]


class DataSchemaResponse(BaseModel):
    connection_id: UUID
    connection_name: str
    schemas: List[str]  # Available schema names
    tables: List[DataTableSchema]


# Query Execution Schemas
class QueryExecutionRequest(BaseModel):
    query: str = Field(..., min_length=1)
    connection_id: UUID
    limit: Optional[int] = Field(default=1000, ge=1, le=10000)
    timeout: Optional[int] = Field(default=30, ge=1, le=300)


class QueryExecutionResponse(BaseModel):
    execution_id: UUID
    status: str
    columns: List[str] = []
    rows: List[List[Any]] = []
    row_count: int
    execution_time_ms: int
    error: Optional[str] = None


# Data Preview Schemas
class DataPreviewRequest(BaseModel):
    connection_id: UUID
    table_name: str
    schema_name: Optional[str] = None
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class DataPreviewResponse(BaseModel):
    columns: List[DataColumnSchema]
    rows: List[List[Any]]
    total_rows: int
    table_name: str
    schema_name: Optional[str] = None
