"""
Celery app configuration.
Broker: Redis
Result backend: Redis
Queues: critical (single screens), default (regular batches), bulk (500+)
"""

from celery import Celery
from kombu import Queue
# pyright: reportMissingImports=false, reportMissingModuleSource=false
from app.config import settings

celery_app = Celery(
    "hiresignal",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=86400,
    task_time_limit=3600,
    task_soft_time_limit=3300,
)

celery_app.conf.include = [
    "app.workers.tasks.screening",
    "app.workers.tasks.email_ingestion",
    "app.workers.tasks.drive_ingestion",
]

celery_app.autodiscover_tasks(["app.workers.tasks"])

celery_app.conf.task_queues = (
    Queue('critical', routing_key='critical'),
    Queue('default', routing_key='default'),
    Queue('bulk', routing_key='bulk'),
)

celery_app.conf.task_routes = {
    'app.workers.tasks.screening.process_single_resume': {'queue': 'critical'},
    'app.workers.tasks.screening.process_screening_job': {'queue': 'default'},
    'app.workers.tasks.email_ingestion.poll_all_email_sources': {'queue': 'default'},
    'app.workers.tasks.email_ingestion.poll_email_source': {'queue': 'default'},
    'app.workers.tasks.drive_ingestion.sync_all_drive_sources': {'queue': 'default'},
    'app.workers.tasks.drive_ingestion.sync_drive_source': {'queue': 'default'},
    'app.workers.tasks.drive_ingestion.get_drive_files': {'queue': 'default'},
}

celery_app.conf.beat_schedule = {
    "poll-email-sources": {
        "task": "app.workers.tasks.email_ingestion.poll_all_email_sources",
        "schedule": 900.0,
        "options": {"queue": "default"},
    },
    "sync-drive-sources": {
        "task": "app.workers.tasks.drive_ingestion.sync_all_drive_sources",
        "schedule": 3600.0,
        "options": {"queue": "default"},
    },
}
