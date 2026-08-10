from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from app.models.dashboard import WidgetType, ChartType


# Dashboard Schemas
class DashboardBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    description: Optional[str] = None
    is_public: bool = False


class DashboardCreate(DashboardBase):
    pass


class DashboardUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(
        None, min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$"
    )
    description: Optional[str] = None
    is_public: Optional[bool] = None
    layout: Optional[Dict[str, Any]] = None
    settings: Optional[Dict[str, Any]] = None


class DashboardInDB(DashboardBase):
    id: UUID
    workspace_id: UUID
    owner_id: UUID
    is_active: bool
    layout: Optional[Dict[str, Any]] = None
    settings: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DashboardResponse(DashboardInDB):
    widget_count: int = 0


class DashboardListResponse(BaseModel):
    dashboards: List[DashboardResponse]
    total: int


# Widget Schemas
class WidgetBase(BaseModel):
    title: Optional[str] = None
    widget_type: WidgetType = WidgetType.CHART
    chart_type: Optional[ChartType] = None
    x: int = Field(default=0, ge=0)
    y: int = Field(default=0, ge=0)
    w: int = Field(default=6, ge=1, le=24)
    h: int = Field(default=4, ge=1, le=24)
    min_w: int = Field(default=2, ge=1)
    min_h: int = Field(default=2, ge=1)
    max_w: Optional[int] = Field(None, ge=1)
    max_h: Optional[int] = Field(None, ge=1)


class WidgetCreate(WidgetBase):
    config: Optional[Dict[str, Any]] = None
    query: Optional[Dict[str, Any]] = None
    data_connection_id: Optional[UUID] = None


class WidgetUpdate(BaseModel):
    title: Optional[str] = None
    widget_type: Optional[WidgetType] = None
    chart_type: Optional[ChartType] = None
    x: Optional[int] = Field(None, ge=0)
    y: Optional[int] = Field(None, ge=0)
    w: Optional[int] = Field(None, ge=1, le=24)
    h: Optional[int] = Field(None, ge=1, le=24)
    min_w: Optional[int] = Field(None, ge=1)
    min_h: Optional[int] = Field(None, ge=1)
    max_w: Optional[int] = Field(None, ge=1)
    max_h: Optional[int] = Field(None, ge=1)
    config: Optional[Dict[str, Any]] = None
    query: Optional[Dict[str, Any]] = None
    data_connection_id: Optional[UUID] = None


class WidgetInDB(WidgetBase):
    id: UUID
    dashboard_id: UUID
    owner_id: UUID
    config: Optional[Dict[str, Any]] = None
    query: Optional[Dict[str, Any]] = None
    data_connection_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WidgetResponse(WidgetInDB):
    pass


class WidgetListResponse(BaseModel):
    widgets: List[WidgetResponse]
    total: int


# Chart Configuration Schemas
class ChartConfig(BaseModel):
    # Common chart options
    x_axis: Optional[Dict[str, Any]] = None
    y_axis: Optional[Dict[str, Any]] = None
    series: List[Dict[str, Any]] = []
    colors: Optional[List[str]] = None
    legend: Optional[Dict[str, Any]] = None
    tooltip: Optional[Dict[str, Any]] = None
    grid: Optional[Dict[str, Any]] = None
    animation: Optional[Dict[str, Any]] = None


class ChartDataResponse(BaseModel):
    columns: List[str]
    rows: List[List[Any]]
    chart_config: Optional[ChartConfig] = None
    query: Optional[str] = None
    execution_time_ms: int = 0
