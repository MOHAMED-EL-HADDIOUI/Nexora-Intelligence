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
    Integer,
    JSON,
    UniqueConstraint,
    Index,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.models.base import Base


class Dashboard(Base):
    """Dashboard model."""

    __tablename__ = "dashboards"

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    slug = Column(String(100), nullable=False)
    is_public = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    layout = Column(JSON, nullable=True)  # Grid layout configuration
    settings = Column(JSON, nullable=True)  # Theme, filters, etc.

    workspace_id = Column(
        UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=False
    )
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Relationships
    workspace = relationship("Workspace", back_populates="dashboards")
    owner = relationship("User", foreign_keys=[owner_id])
    widgets = relationship(
        "Widget", back_populates="dashboard", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("workspace_id", "slug", name="uq_dashboard_workspace_slug"),
        Index("ix_dashboards_workspace_id", "workspace_id"),
    )

    def __repr__(self):
        return f"<Dashboard {self.name}>"


class WidgetType(str, enum.Enum):
    CHART = "chart"
    TABLE = "table"
    METRIC = "metric"
    TEXT = "text"
    FILTER = "filter"
    IMAGE = "image"


class ChartType(str, enum.Enum):
    LINE = "line"
    BAR = "bar"
    AREA = "area"
    PIE = "pie"
    DONUT = "donut"
    SCATTER = "scatter"
    HEATMAP = "heatmap"
    TABLE = "table"
    METRIC = "metric"
    FUNNEL = "funnel"
    GAUGE = "gauge"


class Widget(Base):
    """Widget model for dashboard components."""

    __tablename__ = "widgets"

    title = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    widget_type = Column(Enum(WidgetType), default=WidgetType.CHART, nullable=False)
    chart_type = Column(Enum(ChartType), nullable=True)

    # Position and size in grid layout
    x = Column(Integer, default=0, nullable=False)
    y = Column(Integer, default=0, nullable=False)
    w = Column(Integer, default=6, nullable=False)
    h = Column(Integer, default=4, nullable=False)
    min_w = Column(Integer, default=2, nullable=False)
    min_h = Column(Integer, default=2, nullable=False)
    max_w = Column(Integer, nullable=True)
    max_h = Column(Integer, nullable=True)

    # Configuration
    config = Column(JSON, nullable=True)  # Chart config, query config, etc.
    query = Column(JSON, nullable=True)  # Query definition for data-driven widgets

    # Data source
    data_connection_id = Column(
        UUID(as_uuid=True), ForeignKey("data_connections.id"), nullable=True
    )

    dashboard_id = Column(
        UUID(as_uuid=True), ForeignKey("dashboards.id"), nullable=False
    )
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Relationships
    dashboard = relationship("Dashboard", back_populates="widgets")
    owner = relationship("User", foreign_keys=[owner_id])
    data_connection = relationship("DataConnection", foreign_keys=[data_connection_id])

    __table_args__ = (Index("ix_widgets_dashboard_id", "dashboard_id"),)

    def __repr__(self):
        return f"<Widget {self.title} ({self.widget_type})>"


class QueryExecution(Base):
    """Query execution log for analytics and caching."""

    __tablename__ = "query_executions"

    query_text = Column(Text, nullable=False)
    query_type = Column(String(50), nullable=False)  # sql, nlq, api
    status = Column(String(50), nullable=False)  # pending, running, success, failed
    rows_returned = Column(Integer, nullable=True)
    execution_time_ms = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)

    # Context
    data_connection_id = Column(
        UUID(as_uuid=True), ForeignKey("data_connections.id"), nullable=True
    )
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    widget_id = Column(UUID(as_uuid=True), ForeignKey("widgets.id"), nullable=True)

    # Cache
    cache_key = Column(String(255), nullable=True)
    cached_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    data_connection = relationship("DataConnection")
    user = relationship("User")
    widget = relationship("Widget")

    __table_args__ = (
        Index("ix_query_executions_user_id", "user_id"),
        Index("ix_query_executions_data_connection_id", "data_connection_id"),
        Index("ix_query_executions_created_at", "created_at"),
    )

    def __repr__(self):
        return f"<QueryExecution {self.query_type} {self.status}>"


class NLQueryLog(Base):
    """Natural Language Query log for AI analytics."""

    __tablename__ = "nl_query_logs"

    question = Column(Text, nullable=False)
    generated_sql = Column(Text, nullable=True)
    generated_chart_config = Column(JSON, nullable=True)
    explanation = Column(Text, nullable=True)

    status = Column(String(50), nullable=False)  # success, failed, partial
    error_message = Column(Text, nullable=True)

    # Context
    data_connection_id = Column(
        UUID(as_uuid=True), ForeignKey("data_connections.id"), nullable=False
    )
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    session_id = Column(String(100), nullable=True)  # For conversation context

    # Feedback
    user_feedback = Column(String(20), nullable=True)  # positive, negative
    feedback_comment = Column(Text, nullable=True)

    # Relationships
    data_connection = relationship("DataConnection")
    user = relationship("User")

    __table_args__ = (
        Index("ix_nl_query_logs_user_id", "user_id"),
        Index("ix_nl_query_logs_data_connection_id", "data_connection_id"),
        Index("ix_nl_query_logs_session_id", "session_id"),
    )

    def __repr__(self):
        return f"<NLQueryLog {self.status}>"
