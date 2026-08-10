from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from uuid import UUID
from typing import List, Optional
from datetime import datetime
from app.api.deps import get_db, get_current_active_user
from app.models.user import User, Workspace, WorkspaceMember
from app.models.dashboard import Dashboard, Widget, WidgetType, ChartType
from app.schemas.dashboard import (
    DashboardCreate,
    DashboardUpdate,
    DashboardResponse,
    DashboardListResponse,
    WidgetCreate,
    WidgetUpdate,
    WidgetResponse,
    WidgetListResponse,
)

router = APIRouter(prefix="/dashboards", tags=["Dashboards"])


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

    if required_roles and member.role.value not in required_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions. Required roles: {required_roles}",
        )

    return member


@router.post("", response_model=DashboardResponse, status_code=status.HTTP_201_CREATED)
async def create_dashboard(
    dashboard_data: DashboardCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new dashboard."""
    # Check slug uniqueness within workspace
    # For now, use user's first workspace
    result = await db.execute(
        select(WorkspaceMember.workspace_id).where(
            WorkspaceMember.user_id == current_user.id
        )
    )
    workspace_id = result.scalar_one_or_none()

    if not workspace_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User must be part of a workspace",
        )

    # Check slug uniqueness
    result = await db.execute(
        select(Dashboard).where(
            Dashboard.workspace_id == workspace_id,
            Dashboard.slug == dashboard_data.slug,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dashboard slug already exists in this workspace",
        )

    dashboard = Dashboard(
        name=dashboard_data.name,
        slug=dashboard_data.slug,
        description=dashboard_data.description,
        is_public=dashboard_data.is_public,
        workspace_id=workspace_id,
        owner_id=current_user.id,
    )
    db.add(dashboard)
    await db.commit()
    await db.refresh(dashboard)

    return DashboardResponse.model_validate(dashboard, update={"widget_count": 0})


@router.get("", response_model=DashboardListResponse)
async def list_dashboards(
    workspace_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    skip: int = 0,
    limit: int = 100,
):
    """List dashboards for user's workspaces."""
    # Get user's workspace memberships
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

    query = select(Dashboard).where(
        Dashboard.workspace_id.in_(workspace_ids), Dashboard.is_active == True
    )

    if workspace_id:
        query = query.where(Dashboard.workspace_id == workspace_id)

    # Add widget count subquery
    from sqlalchemy import select as sa_select

    widget_count_subq = (
        sa_select(func.count(Widget.id))
        .where(Widget.dashboard_id == Dashboard.id)
        .scalar_subquery()
    )

    query = query.add_columns(widget_count_subq.label("widget_count"))

    result = await db.execute(
        query.order_by(Dashboard.updated_at.desc()).offset(skip).limit(limit)
    )

    dashboards = []
    for row in result:
        dashboard, widget_count = row
        dashboards.append(
            DashboardResponse.model_validate(
                dashboard, update={"widget_count": widget_count or 0}
            )
        )

    # Get total count
    total_result = await db.execute(
        select(func.count(Dashboard.id)).where(
            Dashboard.workspace_id.in_(workspace_ids), Dashboard.is_active == True
        )
    )
    total = total_result.scalar() or 0

    return DashboardListResponse(dashboards=dashboards, total=total)


@router.get("/{dashboard_id}", response_model=DashboardResponse)
async def get_dashboard(
    dashboard_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific dashboard with widgets."""
    result = await db.execute(
        select(Dashboard, func.count(Widget.id).label("widget_count"))
        .outerjoin(Widget, Widget.dashboard_id == Dashboard.id)
        .where(Dashboard.id == dashboard_id)
        .group_by(Dashboard.id)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found"
        )

    dashboard, widget_count = row

    # Check workspace membership
    await get_workspace_member(dashboard.workspace_id, current_user, db)

    return DashboardResponse.model_validate(
        dashboard, update={"widget_count": widget_count or 0}
    )


@router.put("/{dashboard_id}", response_model=DashboardResponse)
async def update_dashboard(
    dashboard_id: UUID,
    dashboard_data: DashboardUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a dashboard."""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dashboard = result.scalar_one_or_none()

    if not dashboard:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found"
        )

    # Check permissions
    await get_workspace_member(
        dashboard.workspace_id,
        current_user,
        db,
        required_roles=["owner", "admin", "editor"],
    )

    update_data = dashboard_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(dashboard, field, value)

    dashboard.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(dashboard)

    return DashboardResponse.model_validate(dashboard, update={"widget_count": 0})


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(
    dashboard_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a dashboard."""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dashboard = result.scalar_one_or_none()

    if not dashboard:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found"
        )

    # Check permissions - only owner or admin
    await get_workspace_member(
        dashboard.workspace_id, current_user, db, required_roles=["owner", "admin"]
    )

    dashboard.is_active = False
    await db.commit()


# Widget endpoints
@router.post(
    "/{dashboard_id}/widgets",
    response_model=WidgetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_widget(
    dashboard_id: UUID,
    widget_data: WidgetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Add a widget to a dashboard."""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dashboard = result.scalar_one_or_none()

    if not dashboard:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found"
        )

    # Check permissions
    await get_workspace_member(
        dashboard.workspace_id,
        current_user,
        db,
        required_roles=["owner", "admin", "editor"],
    )

    widget = Widget(
        title=widget_data.title,
        widget_type=widget_data.widget_type,
        chart_type=widget_data.chart_type,
        x=widget_data.x,
        y=widget_data.y,
        w=widget_data.w,
        h=widget_data.h,
        min_w=widget_data.min_w,
        min_h=widget_data.min_h,
        max_w=widget_data.max_w,
        max_h=widget_data.max_h,
        config=widget_data.config,
        query=widget_data.query,
        data_connection_id=widget_data.data_connection_id,
        dashboard_id=dashboard_id,
        owner_id=current_user.id,
    )
    db.add(widget)
    await db.commit()
    await db.refresh(widget)

    return widget


@router.get("/{dashboard_id}/widgets", response_model=WidgetListResponse)
async def list_widgets(
    dashboard_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List widgets for a dashboard."""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dashboard = result.scalar_one_or_none()

    if not dashboard:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found"
        )

    # Check workspace membership
    await get_workspace_member(dashboard.workspace_id, current_user, db)

    result = await db.execute(
        select(Widget)
        .where(Widget.dashboard_id == dashboard_id)
        .order_by(Widget.y, Widget.x)
    )
    widgets = result.scalars().all()

    return WidgetListResponse(widgets=widgets, total=len(widgets))


@router.put("/{dashboard_id}/widgets/{widget_id}", response_model=WidgetResponse)
async def update_widget(
    dashboard_id: UUID,
    widget_id: UUID,
    widget_data: WidgetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a widget."""
    result = await db.execute(
        select(Widget).where(
            Widget.id == widget_id, Widget.dashboard_id == dashboard_id
        )
    )
    widget = result.scalar_one_or_none()

    if not widget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found"
        )

    # Check permissions
    await get_workspace_member(
        widget.dashboard.workspace_id,
        current_user,
        db,
        required_roles=["owner", "admin", "editor"],
    )

    update_data = widget_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(widget, field, value)

    widget.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(widget)

    return widget


@router.delete(
    "/{dashboard_id}/widgets/{widget_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_widget(
    dashboard_id: UUID,
    widget_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a widget."""
    result = await db.execute(
        select(Widget).where(
            Widget.id == widget_id, Widget.dashboard_id == dashboard_id
        )
    )
    widget = result.scalar_one_or_none()

    if not widget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found"
        )

    # Check permissions
    await get_workspace_member(
        widget.dashboard.workspace_id,
        current_user,
        db,
        required_roles=["owner", "admin", "editor"],
    )

    await db.delete(widget)
    await db.commit()
