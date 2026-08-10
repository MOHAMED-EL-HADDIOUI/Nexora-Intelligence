from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Scheduled Reports
# ---------------------------------------------------------------------------


class ScheduledReportCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    frequency: str = Field(..., pattern="^(daily|weekly|monthly)$")
    recipients: List[str] = Field(..., min_length=1)
    dashboard_id: UUID
    workspace_id: UUID


class ScheduledReportUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    frequency: Optional[str] = Field(None, pattern="^(daily|weekly|monthly)$")
    recipients: Optional[List[str]] = None
    is_active: Optional[bool] = None


class ScheduledReportResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    frequency: str
    recipients: List[str]
    is_active: bool
    last_run_at: Optional[datetime]
    next_run_at: Optional[datetime]
    dashboard_id: UUID
    workspace_id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Anomaly Alerts
# ---------------------------------------------------------------------------


class AnomalyAlertCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    metric_name: str = Field(..., min_length=1, max_length=255)
    query: str = Field(..., min_length=1)
    threshold_stddev: int = Field(default=2, ge=1, le=10)
    lookback_days: int = Field(default=30, ge=7, le=365)
    recipients: List[str] = Field(..., min_length=1)
    data_connection_id: UUID
    workspace_id: UUID


class AnomalyAlertUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    metric_name: Optional[str] = Field(None, min_length=1, max_length=255)
    query: Optional[str] = None
    threshold_stddev: Optional[int] = Field(None, ge=1, le=10)
    lookback_days: Optional[int] = Field(None, ge=7, le=365)
    recipients: Optional[List[str]] = None
    is_active: Optional[bool] = None


class AnomalyAlertResponse(BaseModel):
    id: UUID
    name: str
    metric_name: str
    query: str
    threshold_stddev: int
    lookback_days: int
    recipients: List[str]
    is_active: bool
    last_checked_at: Optional[datetime]
    last_value: Optional[dict]
    data_connection_id: UUID
    workspace_id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
