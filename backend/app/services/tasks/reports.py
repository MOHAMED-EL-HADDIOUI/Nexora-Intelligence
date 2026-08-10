import asyncio
import logging
from datetime import datetime, timedelta, timezone

from app.services.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="app.services.tasks.reports.run_scheduled_reports", bind=True, max_retries=3
)
def run_scheduled_reports(self):
    """Check for due scheduled reports and send them."""
    _run_async(_run_scheduled_reports_async())


async def _run_scheduled_reports_async():
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import sessionmaker

    from app.core.config import get_settings
    from app.models.dashboard import Dashboard, Widget
    from app.models.data_connection import DataConnection
    from app.models.scheduled_report import ReportFrequency, ScheduledReport
    from app.services.ai import AIService
    from app.services.connectors import ConnectionConfig, get_connector
    from app.services.email import email_service

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL)
    AsyncSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    now = datetime.now(timezone.utc)

    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ScheduledReport).where(
                    ScheduledReport.is_active == True,
                    ScheduledReport.next_run_at <= now,
                )
            )
            reports = result.scalars().all()

            for report in reports:
                try:
                    await _send_report(db, report, settings)
                    # Update next_run_at
                    if report.frequency == ReportFrequency.DAILY:
                        report.next_run_at = now + timedelta(days=1)
                    elif report.frequency == ReportFrequency.WEEKLY:
                        report.next_run_at = now + timedelta(weeks=1)
                    elif report.frequency == ReportFrequency.MONTHLY:
                        report.next_run_at = now + timedelta(days=30)
                    report.last_run_at = now
                    await db.commit()
                    logger.info(f"Sent scheduled report {report.id}: {report.name}")
                except Exception as e:
                    logger.error(f"Failed to send report {report.id}: {e}")
                    await db.rollback()
    finally:
        await engine.dispose()


async def _send_report(db, report, settings):
    from sqlalchemy import select

    from app.models.dashboard import Dashboard, Widget
    from app.models.data_connection import DataConnection
    from app.services.ai import AIService
    from app.services.connectors import ConnectionConfig, get_connector
    from app.services.email import email_service

    # Get dashboard
    result = await db.execute(
        select(Dashboard).where(Dashboard.id == report.dashboard_id)
    )
    dashboard = result.scalar_one_or_none()
    if not dashboard:
        raise ValueError(f"Dashboard {report.dashboard_id} not found")

    # Get widgets with queries
    result = await db.execute(
        select(Widget).where(
            Widget.dashboard_id == dashboard.id,
            Widget.query.isnot(None),
            Widget.data_connection_id.isnot(None),
        )
    )
    widgets = result.scalars().all()

    if not widgets:
        logger.warning(f"No queryable widgets for report {report.id}")
        return

    # Execute queries and collect results
    all_results = []
    for widget in widgets[:5]:  # Limit to 5 widgets per report
        try:
            conn_result = await db.execute(
                select(DataConnection).where(
                    DataConnection.id == widget.data_connection_id
                )
            )
            connection = conn_result.scalar_one_or_none()
            if not connection:
                continue

            sql = (widget.query or {}).get("sql")
            if not sql:
                continue

            config = ConnectionConfig(
                host=connection.host,
                port=connection.port,
                database=connection.database,
                username=connection.username,
                password=connection.password,
                file_path=connection.file_path,
                file_config=connection.file_config,
                ssl_mode=connection.ssl_mode,
                connection_options=connection.connection_options,
            )
            connector = get_connector(connection.source_type.value, config)
            query_result = connector.execute_query(sql, limit=100)
            connector.close()

            all_results.append(
                {
                    "widget_title": widget.title or "Untitled",
                    "columns": query_result["columns"],
                    "rows": query_result["rows"][:20],
                    "row_count": query_result["row_count"],
                }
            )
        except Exception as e:
            logger.warning(f"Widget {widget.id} query failed: {e}")

    if not all_results:
        return

    # Generate AI narrative — narrate_results is sync, run in executor
    ai = AIService()
    loop = asyncio.get_event_loop()
    # Combine all widget results into a single narrative
    combined_columns = []
    combined_rows = []
    for r in all_results:
        combined_columns.append(f"--- {r['widget_title']} ---")
        combined_rows.append([f"Columns: {', '.join(r['columns'])}"])
        for row in r["rows"][:10]:
            combined_rows.append(row)

    narrative = await loop.run_in_executor(
        None,
        lambda: ai.narrate_results(
            question=f"Scheduled report: {report.name}",
            sql="",
            columns=[r["widget_title"] for r in all_results],
            rows=combined_rows,
        ),
    )

    dashboard_url = (
        f"{settings.FRONTEND_URL}/dashboards/{dashboard.id}"
        if hasattr(settings, "FRONTEND_URL")
        else None
    )

    email_service.send_report(
        to=report.recipients,
        report_name=report.name,
        narrative=narrative,
        dashboard_url=dashboard_url,
    )
