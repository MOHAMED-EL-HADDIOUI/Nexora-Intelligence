from celery import Celery
from celery.schedules import crontab
from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "nexora",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.services.tasks.reports",
        "app.services.tasks.anomaly",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,
    worker_max_tasks_per_child=200,
    beat_schedule={
        "run-scheduled-reports": {
            "task": "app.services.tasks.reports.run_scheduled_reports",
            "schedule": crontab(
                minute="*"
            ),  # every minute, checks which reports are due
        },
        "run-anomaly-detection": {
            "task": "app.services.tasks.anomaly.run_anomaly_detection",
            "schedule": crontab(minute="*/15"),  # every 15 minutes
        },
    },
)
