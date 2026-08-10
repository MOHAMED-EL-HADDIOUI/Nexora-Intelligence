import asyncio
import logging
import statistics
from datetime import datetime, timezone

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
    name="app.services.tasks.anomaly.run_anomaly_detection", bind=True, max_retries=3
)
def run_anomaly_detection(self):
    """Check all active anomaly alerts and send notifications for anomalies."""
    _run_async(_run_anomaly_detection_async())


async def _run_anomaly_detection_async():
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import sessionmaker

    from app.core.config import get_settings
    from app.models.data_connection import DataConnection
    from app.models.scheduled_report import AnomalyAlert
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
                select(AnomalyAlert).where(AnomalyAlert.is_active == True)
            )
            alerts = result.scalars().all()

            for alert in alerts:
                try:
                    await _check_anomaly(db, alert, now)
                    await db.commit()
                except Exception as e:
                    logger.error(f"Anomaly check failed for alert {alert.id}: {e}")
                    await db.rollback()
    finally:
        await engine.dispose()


async def _check_anomaly(db, alert, now):
    from sqlalchemy import select

    from app.models.data_connection import DataConnection
    from app.services.ai import AIService
    from app.services.connectors import ConnectionConfig, get_connector
    from app.services.email import email_service

    # Get connection
    result = await db.execute(
        select(DataConnection).where(DataConnection.id == alert.data_connection_id)
    )
    connection = result.scalar_one_or_none()
    if not connection:
        raise ValueError(f"Connection {alert.data_connection_id} not found")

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

    # Execute the metric query — expect a single numeric column
    query_result = connector.execute_query(alert.query, limit=alert.lookback_days + 10)
    connector.close()

    rows = query_result.get("rows", [])
    if len(rows) < 3:
        logger.info(f"Alert {alert.id}: not enough data points ({len(rows)})")
        return

    # Extract numeric values from first column
    try:
        values = [float(row[0]) for row in rows if row[0] is not None]
    except (TypeError, ValueError):
        logger.warning(f"Alert {alert.id}: non-numeric values in result")
        return

    if len(values) < 3:
        return

    # Current value is the most recent (last row)
    current_value = values[-1]
    historical = values[:-1]

    mean = statistics.mean(historical)
    stdev = statistics.stdev(historical) if len(historical) > 1 else 0

    if stdev == 0:
        return  # No variation, can't detect anomalies

    z_score = abs(current_value - mean) / stdev
    threshold = alert.threshold_stddev or 2

    alert.last_checked_at = now
    alert.last_value = {
        "value": current_value,
        "z_score": z_score,
        "mean": mean,
        "stdev": stdev,
    }

    if z_score >= threshold:
        lower = mean - threshold * stdev
        upper = mean + threshold * stdev
        expected_range = f"{lower:.4g} – {upper:.4g}"

        # Get AI explanation — explain_anomaly is sync, run in executor
        ai = AIService()
        loop = asyncio.get_event_loop()
        anomalies = [
            {
                "value": current_value,
                "expected_range": expected_range,
                "historical_mean": round(mean, 4),
                "z_score": round(z_score, 2),
            }
        ]
        explanation = await loop.run_in_executor(
            None,
            lambda: ai.explain_anomaly(
                metric_name=alert.metric_name,
                anomalies=anomalies,
                context=f"Threshold: {threshold} standard deviations. Lookback: {alert.lookback_days} days.",
            ),
        )

        email_service.send_anomaly_alert(
            to=alert.recipients,
            metric_name=alert.metric_name,
            explanation=explanation,
            value=current_value,
            expected_range=expected_range,
        )
        logger.info(f"Anomaly alert sent for {alert.metric_name}: z={z_score:.2f}")
