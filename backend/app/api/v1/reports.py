from datetime import datetime, timedelta, timezone
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.api.deps import get_db, get_current_active_user, get_workspace_member
from app.models.user import User, WorkspaceMember
from app.models.scheduled_report import ScheduledReport, AnomalyAlert, ReportFrequency
from app.schemas.scheduled_report import (
    ScheduledReportCreate,
    ScheduledReportUpdate,
    ScheduledReportResponse,
    AnomalyAlertCreate,
    AnomalyAlertUpdate,
    AnomalyAlertResponse,
)

router = APIRouter(tags=["automation"])


# ---------------------------------------------------------------------------
# Scheduled Reports CRUD
# ---------------------------------------------------------------------------


@router.post(
    "/workspaces/{workspace_id}/reports",
    response_model=ScheduledReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_scheduled_report(
    workspace_id: UUID,
    data: ScheduledReportCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Create a new scheduled report."""
    now = datetime.now(timezone.utc)
    freq = ReportFrequency(data.frequency)
    if freq == ReportFrequency.DAILY:
        next_run = now + timedelta(days=1)
    elif freq == ReportFrequency.WEEKLY:
        next_run = now + timedelta(weeks=1)
    else:
        next_run = now + timedelta(days=30)

    report = ScheduledReport(
        name=data.name,
        description=data.description,
        frequency=freq,
        recipients=data.recipients,
        dashboard_id=data.dashboard_id,
        workspace_id=workspace_id,
        owner_id=current_user.id,
        next_run_at=next_run,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


@router.get(
    "/workspaces/{workspace_id}/reports",
    response_model=List[ScheduledReportResponse],
)
async def list_scheduled_reports(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """List all scheduled reports in a workspace."""
    result = await db.execute(
        select(ScheduledReport)
        .where(ScheduledReport.workspace_id == workspace_id)
        .order_by(ScheduledReport.created_at.desc())
    )
    return result.scalars().all()


@router.get(
    "/workspaces/{workspace_id}/reports/{report_id}",
    response_model=ScheduledReportResponse,
)
async def get_scheduled_report(
    workspace_id: UUID,
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Get a specific scheduled report."""
    result = await db.execute(
        select(ScheduledReport).where(
            ScheduledReport.id == report_id,
            ScheduledReport.workspace_id == workspace_id,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.patch(
    "/workspaces/{workspace_id}/reports/{report_id}",
    response_model=ScheduledReportResponse,
)
async def update_scheduled_report(
    workspace_id: UUID,
    report_id: UUID,
    data: ScheduledReportUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Update a scheduled report."""
    result = await db.execute(
        select(ScheduledReport).where(
            ScheduledReport.id == report_id,
            ScheduledReport.workspace_id == workspace_id,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    update_data = data.model_dump(exclude_unset=True)
    if "frequency" in update_data:
        update_data["frequency"] = ReportFrequency(update_data["frequency"])
    for field, value in update_data.items():
        setattr(report, field, value)

    await db.commit()
    await db.refresh(report)
    return report


@router.delete(
    "/workspaces/{workspace_id}/reports/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_scheduled_report(
    workspace_id: UUID,
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Delete a scheduled report."""
    result = await db.execute(
        select(ScheduledReport).where(
            ScheduledReport.id == report_id,
            ScheduledReport.workspace_id == workspace_id,
        )
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    await db.delete(report)
    await db.commit()


# ---------------------------------------------------------------------------
# Anomaly Alerts CRUD
# ---------------------------------------------------------------------------


@router.post(
    "/workspaces/{workspace_id}/alerts",
    response_model=AnomalyAlertResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_anomaly_alert(
    workspace_id: UUID,
    data: AnomalyAlertCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Create a new anomaly alert."""
    alert = AnomalyAlert(
        name=data.name,
        metric_name=data.metric_name,
        query=data.query,
        threshold_stddev=data.threshold_stddev,
        lookback_days=data.lookback_days,
        recipients=data.recipients,
        data_connection_id=data.data_connection_id,
        workspace_id=workspace_id,
        owner_id=current_user.id,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert


@router.get(
    "/workspaces/{workspace_id}/alerts",
    response_model=List[AnomalyAlertResponse],
)
async def list_anomaly_alerts(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """List all anomaly alerts in a workspace."""
    result = await db.execute(
        select(AnomalyAlert)
        .where(AnomalyAlert.workspace_id == workspace_id)
        .order_by(AnomalyAlert.created_at.desc())
    )
    return result.scalars().all()


@router.get(
    "/workspaces/{workspace_id}/alerts/{alert_id}",
    response_model=AnomalyAlertResponse,
)
async def get_anomaly_alert(
    workspace_id: UUID,
    alert_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Get a specific anomaly alert."""
    result = await db.execute(
        select(AnomalyAlert).where(
            AnomalyAlert.id == alert_id,
            AnomalyAlert.workspace_id == workspace_id,
        )
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.patch(
    "/workspaces/{workspace_id}/alerts/{alert_id}",
    response_model=AnomalyAlertResponse,
)
async def update_anomaly_alert(
    workspace_id: UUID,
    alert_id: UUID,
    data: AnomalyAlertUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Update an anomaly alert."""
    result = await db.execute(
        select(AnomalyAlert).where(
            AnomalyAlert.id == alert_id,
            AnomalyAlert.workspace_id == workspace_id,
        )
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(alert, field, value)

    await db.commit()
    await db.refresh(alert)
    return alert


@router.delete(
    "/workspaces/{workspace_id}/alerts/{alert_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_anomaly_alert(
    workspace_id: UUID,
    alert_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    member: WorkspaceMember = Depends(get_workspace_member),
):
    """Delete an anomaly alert."""
    result = await db.execute(
        select(AnomalyAlert).where(
            AnomalyAlert.id == alert_id,
            AnomalyAlert.workspace_id == workspace_id,
        )
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    await db.delete(alert)
    await db.commit()
