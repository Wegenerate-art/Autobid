from celery import Celery
from celery.schedules import crontab
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

celery_app = Celery(
    "autobid",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["app.tasks.tasks"]
)

celery_app.conf.beat_schedule = {
    "scrape-ted-daily": {
        "task": "app.tasks.tasks.run_ted_scraper",
        "schedule": crontab(hour=6, minute=0),  # Every day at 6:00 AM
    },
    "send-daily-digest": {
        "task": "app.tasks.tasks.send_daily_digest_task",
        "schedule": crontab(hour=7, minute=0),  # Every day at 7:00 AM
    },
    "prune-audit-log": {
        "task": "app.tasks.tasks.prune_audit_log",
        "schedule": crontab(hour=3, minute=15),
    },
}

celery_app.conf.timezone = "Europe/Berlin"
