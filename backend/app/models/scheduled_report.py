import enum

from sqlalchemy import (JSON, Boolean, Column, DateTime, Enum, ForeignKey,
                        Index, Integer, String, Text)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.models.base import Base


class ReportFrequency(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class ScheduledReport(Base):
    """Scheduled report configuration."""

    __tablename__ = "scheduled_reports"

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    frequency = Column(Enum(ReportFrequency), nullable=False)
    recipients = Column(JSON, nullable=False)  # List of email addresses
    is_active = Column(Boolean, default=True, nullable=False)
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True)

    dashboard_id = Column(
        UUID(as_uuid=True), ForeignKey("dashboards.id"), nullable=False
    )
    workspace_id = Column(
        UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=False
    )
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Relationships
    dashboard = relationship("Dashboard")
    workspace = relationship("Workspace")
    owner = relationship("User")

    __table_args__ = (
        Index("ix_scheduled_reports_workspace_id", "workspace_id"),
        Index("ix_scheduled_reports_next_run_at", "next_run_at"),
    )


class AnomalyAlert(Base):
    """Anomaly detection alert configuration."""

    __tablename__ = "anomaly_alerts"

    name = Column(String(255), nullable=False)
    metric_name = Column(String(255), nullable=False)
    query = Column(Text, nullable=False)  # SQL query returning a single numeric value
    threshold_stddev = Column(
        Integer, default=2, nullable=False
    )  # Std deviations from mean
    lookback_days = Column(Integer, default=30, nullable=False)
    recipients = Column(JSON, nullable=False)  # List of email addresses
    is_active = Column(Boolean, default=True, nullable=False)
    last_checked_at = Column(DateTime(timezone=True), nullable=True)
    last_value = Column(JSON, nullable=True)  # Last observed value

    data_connection_id = Column(
        UUID(as_uuid=True), ForeignKey("data_connections.id"), nullable=False
    )
    workspace_id = Column(
        UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=False
    )
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Relationships
    data_connection = relationship("DataConnection")
    workspace = relationship("Workspace")
    owner = relationship("User")

    __table_args__ = (Index("ix_anomaly_alerts_workspace_id", "workspace_id"),)
