import uuid
import enum
from sqlalchemy import (
    Column,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Enum,
    Text,
    UniqueConstraint,
    Index,
    Integer,
    JSON,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.models.base import Base


class DataSourceType(str, enum.Enum):
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    SNOWFLAKE = "snowflake"
    BIGQUERY = "bigquery"
    REDSHIFT = "redshift"
    CSV = "csv"
    EXCEL = "excel"
    GOOGLE_SHEETS = "google_sheets"
    REST_API = "rest_api"


class DataConnection(Base):
    """Data connection model for connecting to various data sources."""

    __tablename__ = "data_connections"

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    source_type = Column(Enum(DataSourceType), nullable=False)

    # Connection configuration (encrypted in production)
    host = Column(String(255), nullable=True)
    port = Column(Integer, nullable=True)
    database = Column(String(255), nullable=True)
    username = Column(String(255), nullable=True)
    password = Column(Text, nullable=True)  # Encrypted

    # For file-based sources
    file_path = Column(String(500), nullable=True)
    file_config = Column(JSON, nullable=True)  # Sheet name, header row, etc.

    # For API sources
    api_base_url = Column(String(500), nullable=True)
    api_headers = Column(JSON, nullable=True)
    api_auth = Column(JSON, nullable=True)

    # SSL/Connection options
    ssl_mode = Column(String(50), nullable=True)
    connection_options = Column(JSON, nullable=True)

    # Metadata
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    workspace_id = Column(
        UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=False
    )
    is_active = Column(Boolean, default=True, nullable=False)
    last_tested_at = Column(DateTime(timezone=True), nullable=True)
    last_tested_status = Column(String(50), nullable=True)  # success, failed
    last_tested_error = Column(Text, nullable=True)

    # Schema cache
    schema_cache = Column(JSON, nullable=True)
    schema_cached_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    owner = relationship(
        "User", back_populates="data_connections", foreign_keys=[owner_id]
    )
    workspace = relationship("Workspace", back_populates="data_connections")
    tables = relationship(
        "DataTable", back_populates="connection", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_data_connections_workspace_id", "workspace_id"),
        Index("ix_data_connections_owner_id", "owner_id"),
    )

    def __repr__(self):
        return f"<DataConnection {self.name} ({self.source_type})>"


class DataTable(Base):
    """Data table model representing a table/view in a data source."""

    __tablename__ = "data_tables"

    name = Column(String(255), nullable=False)
    schema_name = Column(String(255), nullable=True)
    display_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    table_type = Column(String(50), nullable=True)  # table, view, materialized_view
    row_count = Column(Integer, nullable=True)

    connection_id = Column(
        UUID(as_uuid=True), ForeignKey("data_connections.id"), nullable=False
    )

    # Relationships
    connection = relationship("DataConnection", back_populates="tables")
    columns = relationship(
        "DataColumn", back_populates="table", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint(
            "connection_id",
            "schema_name",
            "name",
            name="uq_table_connection_schema_name",
        ),
        Index("ix_data_tables_connection_id", "connection_id"),
    )

    def __repr__(self):
        return f"<DataTable {self.name}>"


class DataColumn(Base):
    """Data column model representing a column in a table."""

    __tablename__ = "data_columns"

    name = Column(String(255), nullable=False)
    display_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    data_type = Column(
        String(100), nullable=False
    )  # string, integer, float, boolean, date, datetime, json, etc.
    is_nullable = Column(Boolean, default=True, nullable=False)
    is_primary_key = Column(Boolean, default=False, nullable=False)
    is_foreign_key = Column(Boolean, default=False, nullable=False)
    ordinal_position = Column(Integer, nullable=True)
    character_maximum_length = Column(Integer, nullable=True)
    numeric_precision = Column(Integer, nullable=True)
    numeric_scale = Column(Integer, nullable=True)
    default_value = Column(Text, nullable=True)
    sample_values = Column(JSON, nullable=True)  # For AI context

    table_id = Column(UUID(as_uuid=True), ForeignKey("data_tables.id"), nullable=False)

    # Relationships
    table = relationship("DataTable", back_populates="columns")

    __table_args__ = (
        UniqueConstraint("table_id", "name", name="uq_column_table_name"),
        Index("ix_data_columns_table_id", "table_id"),
    )

    def __repr__(self):
        return f"<DataColumn {self.name}: {self.data_type}>"
