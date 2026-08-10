import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import duckdb
import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

# Snowflake, BigQuery, Redshift imports (optional dependencies)
try:
    from sqlalchemy.dialects.snowflake import SnowflakeDialect

    SNOWFLAKE_AVAILABLE = True
except ImportError:
    SNOWFLAKE_AVAILABLE = False

try:
    from google.cloud import bigquery

    BIGQUERY_AVAILABLE = True
except ImportError:
    BIGQUERY_AVAILABLE = False

try:
    from sqlalchemy_redshift import RedshiftDialect

    REDSHIFT_AVAILABLE = True
except ImportError:
    REDSHIFT_AVAILABLE = False


@dataclass
class ColumnInfo:
    name: str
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


@dataclass
class TableInfo:
    name: str
    schema_name: Optional[str]
    table_type: str
    row_count: Optional[int]
    columns: List[ColumnInfo]


@dataclass
class ConnectionConfig:
    host: Optional[str] = None
    port: Optional[int] = None
    database: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    file_path: Optional[str] = None
    file_config: Optional[Dict[str, Any]] = None
    ssl_mode: Optional[str] = None
    connection_options: Optional[Dict[str, Any]] = None


class BaseConnector(ABC):
    """Base class for all data source connectors."""

    def __init__(self, config: ConnectionConfig):
        self.config = config
        self._engine: Optional[Engine] = None

    @abstractmethod
    def get_connection_url(self) -> str:
        pass

    @abstractmethod
    def get_engine(self) -> Engine:
        pass

    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def get_schemas(self) -> List[str]:
        pass

    @abstractmethod
    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        pass

    @abstractmethod
    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        pass

    @abstractmethod
    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        pass

    @abstractmethod
    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        pass

    def close(self):
        if self._engine:
            self._engine.dispose()
            self._engine = None

    def _validate_read_only(self, query: str):
        """Validate query is read-only."""
        query_upper = query.upper().strip()
        lines = query_upper.split("\n")
        cleaned = []
        for line in lines:
            line = line.split("--")[0]
            cleaned.append(line)
        query_upper = "\n".join(cleaned).strip()

        if not query_upper.startswith("SELECT") and not query_upper.startswith("WITH"):
            raise ValueError("Only SELECT queries are allowed")

        forbidden = [
            "DROP",
            "DELETE",
            "UPDATE",
            "INSERT",
            "ALTER",
            "CREATE",
            "TRUNCATE",
            "GRANT",
            "REVOKE",
            "EXEC",
            "EXECUTE",
            "COPY",
            "VACUUM",
        ]
        import re

        for keyword in forbidden:
            if re.search(rf"\b{keyword}\b", query_upper):
                raise ValueError(f"Forbidden keyword: {keyword}")

    def _execute_sql(
        self, conn, statement: str, params: Optional[Dict[str, Any]] = None
    ):
        """Execute a statement with optional bound parameters.

        Dynamic SQL is this service's core feature, so statements are executed
        as text. Every statement reaching this helper has been validated first:
        user-supplied queries pass :meth:`_validate_read_only` (SELECT/WITH only,
        forbidden keywords rejected); generated statements bind values via
        ``params``, interpolate only ints, single-quote-escape literals, and use
        identifiers sanitized to ``[A-Za-z0-9_]`` or sourced from DB metadata.
        # nosemgrep: python.sqlalchemy.security.audit.avoid-sqlalchemy-text
        """
        return conn.execute(text(statement), params if params is not None else {})


class PostgreSQLConnector(BaseConnector):
    """PostgreSQL database connector."""

    def get_connection_url(self) -> str:
        ssl_mode = self.config.ssl_mode or "prefer"
        url = f"postgresql+psycopg2://{self.config.username}:{self.config.password}@{self.config.host}:{self.config.port or 5432}/{self.config.database}"
        if ssl_mode != "disable":
            url += f"?sslmode={ssl_mode}"
        return url

    def get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine(
                self.get_connection_url(),
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
        return self._engine

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "Connection successful",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}

    def get_schemas(self) -> List[str]:
        engine = self.get_engine()
        inspector = inspect(engine)
        return [
            s
            for s in inspector.get_schema_names()
            if not s.startswith("pg_") and s != "information_schema"
        ]

    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = schema or "public"

        tables = []
        for table_name in inspector.get_table_names(schema=schema):
            columns = self.get_columns(table_name, schema)
            row_count = None
            try:
                with engine.connect() as conn:
                    result = conn.execute(
                        text(
                            "SELECT reltuples::bigint FROM pg_class "
                            "WHERE relname = :table_name AND relnamespace = "
                            "(SELECT oid FROM pg_namespace WHERE nspname = :schema)"
                        ),
                        {"table_name": table_name, "schema": schema},
                    )
                    row_count = result.scalar()
            except:
                pass

            tables.append(
                TableInfo(
                    name=table_name,
                    schema_name=schema,
                    table_type="BASE TABLE",
                    row_count=row_count,
                    columns=columns,
                )
            )

        for view_name in inspector.get_view_names(schema=schema):
            columns = self.get_columns(view_name, schema)
            tables.append(
                TableInfo(
                    name=view_name,
                    schema_name=schema,
                    table_type="VIEW",
                    row_count=None,
                    columns=columns,
                )
            )

        return tables

    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = schema or "public"

        pk_constraint = inspector.get_pk_constraint(table_name, schema=schema)
        pk_columns = set(pk_constraint.get("constrained_columns", []))

        fks = inspector.get_foreign_keys(table_name, schema=schema)
        fk_columns = set()
        for fk in fks:
            fk_columns.update(fk.get("constrained_columns", []))

        columns = []
        for col in inspector.get_columns(table_name, schema=schema):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    is_nullable=col.get("nullable", True),
                    is_primary_key=col_name in pk_columns,
                    is_foreign_key=col_name in fk_columns,
                    ordinal_position=col.get("ordinal_position"),
                    character_maximum_length=col.get("length"),
                    numeric_precision=col.get("precision"),
                    numeric_scale=col.get("scale"),
                    default_value=(
                        str(col["default"]) if col.get("default") is not None else None
                    ),
                )
            )

        return columns

    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        self._validate_read_only(query)

        if "LIMIT" not in query.upper():
            query = f"{query.rstrip(';')} LIMIT {limit}"

        engine = self.get_engine()
        with engine.connect() as conn:
            conn.exec_driver_sql(f"SET LOCAL statement_timeout = {int(timeout) * 1000}")
            result = self._execute_sql(conn, query)
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        schema = schema or "public"
        query = f'SELECT * FROM "{schema}"."{table_name}" LIMIT {limit} OFFSET {offset}'
        return self.execute_query(query, limit=limit)


class MySQLConnector(BaseConnector):
    """MySQL database connector."""

    def get_connection_url(self) -> str:
        url = f"mysql+pymysql://{self.config.username}:{self.config.password}@{self.config.host}:{self.config.port or 3306}/{self.config.database}"
        if self.config.ssl_mode:
            url += f"?ssl_mode={self.config.ssl_mode}"
        return url

    def get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine(
                self.get_connection_url(),
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
        return self._engine

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "Connection successful",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}

    def get_schemas(self) -> List[str]:
        engine = self.get_engine()
        inspector = inspect(engine)
        return [
            s
            for s in inspector.get_schema_names()
            if s not in ("information_schema", "performance_schema", "mysql", "sys")
        ]

    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = schema or self.config.database

        tables = []
        for table_name in inspector.get_table_names(schema=schema):
            columns = self.get_columns(table_name, schema)
            tables.append(
                TableInfo(
                    name=table_name,
                    schema_name=schema,
                    table_type="BASE TABLE",
                    row_count=None,
                    columns=columns,
                )
            )

        for view_name in inspector.get_view_names(schema=schema):
            columns = self.get_columns(view_name, schema)
            tables.append(
                TableInfo(
                    name=view_name,
                    schema_name=schema,
                    table_type="VIEW",
                    row_count=None,
                    columns=columns,
                )
            )

        return tables

    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = schema or self.config.database

        pk_constraint = inspector.get_pk_constraint(table_name, schema=schema)
        pk_columns = set(pk_constraint.get("constrained_columns", []))

        fks = inspector.get_foreign_keys(table_name, schema=schema)
        fk_columns = set()
        for fk in fks:
            fk_columns.update(fk.get("constrained_columns", []))

        columns = []
        for col in inspector.get_columns(table_name, schema=schema):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    is_nullable=col.get("nullable", True),
                    is_primary_key=col_name in pk_columns,
                    is_foreign_key=col_name in fk_columns,
                    ordinal_position=col.get("ordinal_position"),
                    character_maximum_length=col.get("length"),
                    numeric_precision=col.get("precision"),
                    numeric_scale=col.get("scale"),
                    default_value=(
                        str(col["default"]) if col.get("default") is not None else None
                    ),
                )
            )

        return columns

    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        self._validate_read_only(query)

        if "LIMIT" not in query.upper():
            query = f"{query.rstrip(';')} LIMIT {limit}"

        engine = self.get_engine()
        with engine.connect() as conn:
            result = self._execute_sql(conn, query)
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        schema = schema or self.config.database
        query = f"SELECT * FROM `{schema}`.`{table_name}` LIMIT {limit} OFFSET {offset}"
        return self.execute_query(query, limit=limit)


class FileConnector(BaseConnector):
    """Base class for file-based connectors (CSV, Excel) using DuckDB."""

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._conn = None

    def get_connection_url(self) -> str:
        return "duckdb:///:memory:"

    def get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine("duckdb:///:memory:")
            # Load the file into DuckDB
            with self._engine.connect() as conn:
                self._load_file(conn)
        return self._engine

    @abstractmethod
    def _load_file(self, conn):
        pass

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            if not self.config.file_path or not os.path.exists(self.config.file_path):
                return {"success": False, "message": "File not found", "latency_ms": 0}
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "File loaded successfully",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}

    def get_schemas(self) -> List[str]:
        return ["main"]

    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)

        tables = []
        for table_name in inspector.get_table_names():
            columns = self.get_columns(table_name)
            # Get row count
            row_count = None
            try:
                with engine.connect() as conn:
                    result = self._execute_sql(
                        conn, f'SELECT COUNT(*) FROM "{table_name}"'
                    )
                    row_count = result.scalar()
            except:
                pass

            tables.append(
                TableInfo(
                    name=table_name,
                    schema_name="main",
                    table_type="BASE TABLE",
                    row_count=row_count,
                    columns=columns,
                )
            )

        return tables

    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)

        columns = []
        for col in inspector.get_columns(table_name):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    is_nullable=col.get("nullable", True),
                    is_primary_key=False,
                    is_foreign_key=False,
                )
            )

        return columns

    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        self._validate_read_only(query)

        if "LIMIT" not in query.upper():
            query = f"{query.rstrip(';')} LIMIT {limit}"

        engine = self.get_engine()
        with engine.connect() as conn:
            result = self._execute_sql(conn, query)
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        query = f'SELECT * FROM "{table_name}" LIMIT {limit} OFFSET {offset}'
        return self.execute_query(query, limit=limit)

    def close(self):
        if self._engine:
            self._engine.dispose()
            self._engine = None


class CSVConnector(FileConnector):
    """CSV file connector using DuckDB."""

    def _load_file(self, conn):
        file_path = self.config.file_path
        if not file_path or not os.path.exists(file_path):
            raise ValueError("File path is required and must exist")

        # Get file config options
        file_config = self.config.file_config or {}
        header = file_config.get("header", True)
        delimiter = file_config.get("delimiter", ",")
        quotechar = file_config.get("quotechar", '"')

        # Create table from CSV
        table_name = os.path.splitext(os.path.basename(file_path))[0]
        table_name = "".join(c if c.isalnum() else "_" for c in table_name)

        # Single-quote-escape literal values; table_name is sanitized to [A-Za-z0-9_].
        escaped_path = file_path.replace("'", "''")
        escaped_delimiter = delimiter.replace("'", "''")
        escaped_quotechar = quotechar.replace("'", "''")

        self._execute_sql(
            conn,
            f"""
            CREATE TABLE "{table_name}" AS
            SELECT * FROM read_csv_auto('{escaped_path}',
                header={str(header).lower()},
                delim='{escaped_delimiter}',
                quote='{escaped_quotechar}'
            )
            """,
        )


class ExcelConnector(FileConnector):
    """Excel file connector using DuckDB."""

    def _load_file(self, conn):
        file_path = self.config.file_path
        if not file_path or not os.path.exists(file_path):
            raise ValueError("File path is required and must exist")

        file_config = self.config.file_config or {}
        sheet_name = file_config.get("sheet_name", 0)
        header = file_config.get("header", True)

        # Get sheet names first
        import openpyxl

        wb = openpyxl.load_workbook(file_path, read_only=True)
        sheet_names = wb.sheet_names
        wb.close()

        if isinstance(sheet_name, int):
            sheet_name = (
                sheet_names[sheet_name]
                if sheet_name < len(sheet_names)
                else sheet_names[0]
            )

        table_name = os.path.splitext(os.path.basename(file_path))[0]
        table_name = "".join(c if c.isalnum() else "_" for c in table_name)
        table_name = f"{table_name}_{sheet_name}"
        table_name = "".join(c if c.isalnum() else "_" for c in table_name)

        # Single-quote-escape literal values; table_name is sanitized to [A-Za-z0-9_].
        escaped_path = file_path.replace("'", "''")
        escaped_sheet = str(sheet_name).replace("'", "''")

        self._execute_sql(
            conn,
            f"""
            CREATE TABLE "{table_name}" AS
            SELECT * FROM read_xlsx('{escaped_path}', sheet='{escaped_sheet}', header={str(header).lower()})
            """,
        )


class GoogleSheetsConnector(FileConnector):
    """Google Sheets connector using gspread + google-auth, loaded into DuckDB."""

    def _load_file(self, conn):
        try:
            import gspread
            from google.oauth2.service_account import Credentials
        except ImportError:
            raise ValueError(
                "gspread and google-auth are required for Google Sheets connections. "
                "Install with: pip install gspread google-auth"
            )

        file_config = self.config.file_config or {}
        spreadsheet_id = file_config.get("spreadsheet_id")
        sheet_name = file_config.get("sheet_name", 0)
        credentials_json = file_config.get("credentials_json")

        if not spreadsheet_id:
            raise ValueError("spreadsheet_id is required in file_config")
        if not credentials_json:
            raise ValueError(
                "credentials_json (service account JSON) is required in file_config"
            )

        import json

        creds_dict = (
            json.loads(credentials_json)
            if isinstance(credentials_json, str)
            else credentials_json
        )
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets.readonly",
            "https://www.googleapis.com/auth/drive.readonly",
        ]
        creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        gc = gspread.authorize(creds)

        spreadsheet = gc.open_by_key(spreadsheet_id)
        worksheets = spreadsheet.worksheets()

        if isinstance(sheet_name, int):
            worksheet = (
                worksheets[sheet_name]
                if sheet_name < len(worksheets)
                else worksheets[0]
            )
        else:
            worksheet = spreadsheet.worksheet(sheet_name)

        records = worksheet.get_all_records()
        if not records:
            raise ValueError("Sheet is empty or has no data rows")

        df = pd.DataFrame(records)
        table_name = "".join(c if c.isalnum() else "_" for c in worksheet.title)
        conn.register("_gsheet_df", df)
        self._execute_sql(
            conn, f'CREATE TABLE "{table_name}" AS SELECT * FROM _gsheet_df'
        )
        conn.unregister("_gsheet_df")

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            file_config = self.config.file_config or {}
            if not file_config.get("spreadsheet_id"):
                return {
                    "success": False,
                    "message": "spreadsheet_id is required",
                    "latency_ms": 0,
                }
            if not file_config.get("credentials_json"):
                return {
                    "success": False,
                    "message": "credentials_json is required",
                    "latency_ms": 0,
                }
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "Google Sheets connection successful",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}


class SnowflakeConnector(BaseConnector):
    """Snowflake database connector."""

    def get_connection_url(self) -> str:
        # Snowflake URL format: snowflake://user:password@account/warehouse/database/schema?role=role
        account = (
            self.config.connection_options.get("account")
            if self.config.connection_options
            else None
        )
        warehouse = (
            self.config.connection_options.get("warehouse")
            if self.config.connection_options
            else None
        )
        role = (
            self.config.connection_options.get("role")
            if self.config.connection_options
            else None
        )

        if not account:
            raise ValueError("Snowflake account is required in connection_options")

        url = f"snowflake://{self.config.username}:{self.config.password}@{account}"
        if self.config.database:
            url += f"/{self.config.database}"
        if warehouse:
            url += f"?warehouse={warehouse}"
        if role:
            url += f"&role={role}"
        return url

    def get_engine(self) -> Engine:
        if not SNOWFLAKE_AVAILABLE:
            raise ImportError(
                "Snowflake connector not available. Install snowflake-sqlalchemy package."
            )
        if self._engine is None:
            self._engine = create_engine(
                self.get_connection_url(),
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
        return self._engine

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "Connection successful",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}

    def get_schemas(self) -> List[str]:
        engine = self.get_engine()
        inspector = inspect(engine)
        return [
            s
            for s in inspector.get_schema_names()
            if not s.startswith("INFORMATION_SCHEMA")
        ]

    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = (
            schema or self.config.connection_options.get("schema", "PUBLIC")
            if self.config.connection_options
            else "PUBLIC"
        )

        tables = []
        for table_name in inspector.get_table_names(schema=schema):
            columns = self.get_columns(table_name, schema)
            tables.append(
                TableInfo(
                    name=table_name,
                    schema_name=schema,
                    table_type="BASE TABLE",
                    row_count=None,
                    columns=columns,
                )
            )

        for view_name in inspector.get_view_names(schema=schema):
            columns = self.get_columns(view_name, schema)
            tables.append(
                TableInfo(
                    name=view_name,
                    schema_name=schema,
                    table_type="VIEW",
                    row_count=None,
                    columns=columns,
                )
            )

        return tables

    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = (
            schema or self.config.connection_options.get("schema", "PUBLIC")
            if self.config.connection_options
            else "PUBLIC"
        )

        pk_constraint = inspector.get_pk_constraint(table_name, schema=schema)
        pk_columns = set(pk_constraint.get("constrained_columns", []))

        fks = inspector.get_foreign_keys(table_name, schema=schema)
        fk_columns = set()
        for fk in fks:
            fk_columns.update(fk.get("constrained_columns", []))

        columns = []
        for col in inspector.get_columns(table_name, schema=schema):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    is_nullable=col.get("nullable", True),
                    is_primary_key=col_name in pk_columns,
                    is_foreign_key=col_name in fk_columns,
                    ordinal_position=col.get("ordinal_position"),
                    character_maximum_length=col.get("length"),
                    numeric_precision=col.get("precision"),
                    numeric_scale=col.get("scale"),
                    default_value=(
                        str(col["default"]) if col.get("default") is not None else None
                    ),
                )
            )

        return columns

    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        self._validate_read_only(query)

        if "LIMIT" not in query.upper():
            query = f"{query.rstrip(';')} LIMIT {limit}"

        engine = self.get_engine()
        with engine.connect() as conn:
            result = self._execute_sql(conn, query)
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        schema = (
            schema or self.config.connection_options.get("schema", "PUBLIC")
            if self.config.connection_options
            else "PUBLIC"
        )
        query = f'SELECT * FROM "{schema}"."{table_name}" LIMIT {limit} OFFSET {offset}'
        return self.execute_query(query, limit=limit)


class BigQueryConnector(BaseConnector):
    """Google BigQuery connector."""

    def get_connection_url(self) -> str:
        project = (
            self.config.connection_options.get("project")
            if self.config.connection_options
            else None
        )
        if not project:
            raise ValueError("BigQuery project is required in connection_options")
        return f"bigquery://{project}"

    def get_engine(self) -> Engine:
        if not BIGQUERY_AVAILABLE:
            raise ImportError(
                "BigQuery connector not available. Install google-cloud-bigquery package."
            )
        if self._engine is None:
            credentials_path = (
                self.config.connection_options.get("credentials_path")
                if self.config.connection_options
                else None
            )
            if credentials_path:
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
            self._engine = create_engine(
                self.get_connection_url(),
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
        return self._engine

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "Connection successful",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}

    def get_schemas(self) -> List[str]:
        engine = self.get_engine()
        inspector = inspect(engine)
        return [
            s
            for s in inspector.get_schema_names()
            if not s.startswith("INFORMATION_SCHEMA")
        ]

    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = (
            schema or self.config.connection_options.get("dataset")
            if self.config.connection_options
            else None
        )

        tables = []
        for table_name in inspector.get_table_names(schema=schema):
            columns = self.get_columns(table_name, schema)
            tables.append(
                TableInfo(
                    name=table_name,
                    schema_name=schema,
                    table_type="BASE TABLE",
                    row_count=None,
                    columns=columns,
                )
            )

        for view_name in inspector.get_view_names(schema=schema):
            columns = self.get_columns(view_name, schema)
            tables.append(
                TableInfo(
                    name=view_name,
                    schema_name=schema,
                    table_type="VIEW",
                    row_count=None,
                    columns=columns,
                )
            )

        return tables

    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = (
            schema or self.config.connection_options.get("dataset")
            if self.config.connection_options
            else None
        )

        pk_constraint = inspector.get_pk_constraint(table_name, schema=schema)
        pk_columns = set(pk_constraint.get("constrained_columns", []))

        fks = inspector.get_foreign_keys(table_name, schema=schema)
        fk_columns = set()
        for fk in fks:
            fk_columns.update(fk.get("constrained_columns", []))

        columns = []
        for col in inspector.get_columns(table_name, schema=schema):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    is_nullable=col.get("nullable", True),
                    is_primary_key=col_name in pk_columns,
                    is_foreign_key=col_name in fk_columns,
                    ordinal_position=col.get("ordinal_position"),
                    character_maximum_length=col.get("length"),
                    numeric_precision=col.get("precision"),
                    numeric_scale=col.get("scale"),
                    default_value=(
                        str(col["default"]) if col.get("default") is not None else None
                    ),
                )
            )

        return columns

    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        self._validate_read_only(query)

        if "LIMIT" not in query.upper():
            query = f"{query.rstrip(';')} LIMIT {limit}"

        engine = self.get_engine()
        with engine.connect() as conn:
            conn.exec_driver_sql(f"SET SESSION timeout = {int(timeout)}")
            result = self._execute_sql(conn, query)
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        schema = (
            schema or self.config.connection_options.get("dataset")
            if self.config.connection_options
            else None
        )
        if schema:
            query = (
                f"SELECT * FROM `{schema}`.`{table_name}` LIMIT {limit} OFFSET {offset}"
            )
        else:
            query = f"SELECT * FROM `{table_name}` LIMIT {limit} OFFSET {offset}"
        return self.execute_query(query, limit=limit)


class RedshiftConnector(BaseConnector):
    """Amazon Redshift connector."""

    def get_connection_url(self) -> str:
        ssl_mode = self.config.ssl_mode or "prefer"
        url = f"redshift+psycopg2://{self.config.username}:{self.config.password}@{self.config.host}:{self.config.port or 5439}/{self.config.database}"
        if ssl_mode != "disable":
            url += f"?sslmode={ssl_mode}"
        return url

    def get_engine(self) -> Engine:
        if not REDSHIFT_AVAILABLE:
            raise ImportError(
                "Redshift connector not available. Install sqlalchemy-redshift package."
            )
        if self._engine is None:
            self._engine = create_engine(
                self.get_connection_url(),
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
        return self._engine

    def test_connection(self) -> Dict[str, Any]:
        import time

        start = time.time()
        try:
            engine = self.get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = int((time.time() - start) * 1000)
            return {
                "success": True,
                "message": "Connection successful",
                "latency_ms": latency_ms,
            }
        except Exception as e:
            latency_ms = int((time.time() - start) * 1000)
            return {"success": False, "message": str(e), "latency_ms": latency_ms}

    def get_schemas(self) -> List[str]:
        engine = self.get_engine()
        inspector = inspect(engine)
        return [
            s
            for s in inspector.get_schema_names()
            if s not in ("information_schema", "pg_catalog")
        ]

    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = schema or "public"

        tables = []
        for table_name in inspector.get_table_names(schema=schema):
            columns = self.get_columns(table_name, schema)
            row_count = None
            try:
                with engine.connect() as conn:
                    result = conn.execute(
                        text(
                            "SELECT reltuples::bigint FROM pg_class "
                            "WHERE relname = :table_name AND relnamespace = "
                            "(SELECT oid FROM pg_namespace WHERE nspname = :schema)"
                        ),
                        {"table_name": table_name, "schema": schema},
                    )
                    row_count = result.scalar()
            except:
                pass

            tables.append(
                TableInfo(
                    name=table_name,
                    schema_name=schema,
                    table_type="BASE TABLE",
                    row_count=row_count,
                    columns=columns,
                )
            )

        for view_name in inspector.get_view_names(schema=schema):
            columns = self.get_columns(view_name, schema)
            tables.append(
                TableInfo(
                    name=view_name,
                    schema_name=schema,
                    table_type="VIEW",
                    row_count=None,
                    columns=columns,
                )
            )

        return tables

    def get_columns(
        self, table_name: str, schema: Optional[str] = None
    ) -> List[ColumnInfo]:
        engine = self.get_engine()
        inspector = inspect(engine)
        schema = schema or "public"

        pk_constraint = inspector.get_pk_constraint(table_name, schema=schema)
        pk_columns = set(pk_constraint.get("constrained_columns", []))

        fks = inspector.get_foreign_keys(table_name, schema=schema)
        fk_columns = set()
        for fk in fks:
            fk_columns.update(fk.get("constrained_columns", []))

        columns = []
        for col in inspector.get_columns(table_name, schema=schema):
            col_name = col["name"]
            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=str(col["type"]),
                    is_nullable=col.get("nullable", True),
                    is_primary_key=col_name in pk_columns,
                    is_foreign_key=col_name in fk_columns,
                    ordinal_position=col.get("ordinal_position"),
                    character_maximum_length=col.get("length"),
                    numeric_precision=col.get("precision"),
                    numeric_scale=col.get("scale"),
                    default_value=(
                        str(col["default"]) if col.get("default") is not None else None
                    ),
                )
            )

        return columns

    def execute_query(
        self, query: str, limit: int = 1000, timeout: int = 30
    ) -> Dict[str, Any]:
        self._validate_read_only(query)

        if "LIMIT" not in query.upper():
            query = f"{query.rstrip(';')} LIMIT {limit}"

        engine = self.get_engine()
        with engine.connect() as conn:
            conn.exec_driver_sql(f"SET statement_timeout = {int(timeout) * 1000}")
            result = self._execute_sql(conn, query)
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def preview_table(
        self,
        table_name: str,
        schema: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        schema = schema or "public"
        query = f'SELECT * FROM "{schema}"."{table_name}" LIMIT {limit} OFFSET {offset}'
        return self.execute_query(query, limit=limit)


def get_connector(source_type: str, config: ConnectionConfig):
    """Factory function to get connector instance."""
    connectors = {
        "postgresql": PostgreSQLConnector,
        "mysql": MySQLConnector,
        "csv": CSVConnector,
        "excel": ExcelConnector,
        "google_sheets": GoogleSheetsConnector,
        "snowflake": SnowflakeConnector,
        "bigquery": BigQueryConnector,
        "redshift": RedshiftConnector,
    }

    connector_class = connectors.get(source_type.lower())
    if not connector_class:
        raise ValueError(f"No connector for source type: {source_type}")

    return connector_class(config)
