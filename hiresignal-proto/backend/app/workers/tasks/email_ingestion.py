"""
Celery task: Poll all active email sources every 15 minutes.

Register in celery_app.py beat_schedule:

celery_app.conf.beat_schedule = {
    "poll-email-sources": {
        "task": "app.workers.tasks.email_ingestion.poll_all_email_sources",
        "schedule": 900.0,  # 15 minutes
        "options": {"queue": "default"},
    },
}
"""

import logging
from datetime import datetime

from app.workers.celery_app import celery_app
from app.config import settings

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.tasks.email_ingestion.poll_all_email_sources",
    bind=True,
    max_retries=3,
)
def poll_all_email_sources(self):
    """
    Runs every 15 minutes. Polls all active email sources.
    """
    try:
        from app.database import sync_session
        from app.models.source import EmailSource
        from app.services.email_service import EmailService
        from app.services.storage_service import StorageService
        from app.services.job_service import JobService

        email_svc = EmailService(fernet_key=settings.fernet_key)
        storage_svc = StorageService()

        with sync_session() as db:
            sources = (
                db.query(EmailSource).filter(EmailSource.is_active == True).all()
            )
            logger.info(f"Polling {len(sources)} active email sources")

            for source in sources:
                try:
                    job_svc = JobService(db)
                    stats = email_svc.poll_inbox(source, storage_svc, job_svc)

                    source.last_polled_at = datetime.utcnow()
                    source.emails_processed += stats["attachments_saved"]
                    db.commit()

                    logger.info(f"Email poll {source.email_address}: {stats}")

                except Exception as e:
                    logger.error(
                        f"Email poll failed for {source.id}: {e}"
                    )
                    db.rollback()

    except Exception as e:
        logger.error(f"Email polling task failed: {e}")
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(
    name="app.workers.tasks.email_ingestion.poll_email_source",
    bind=True,
    max_retries=3,
)
def poll_email_source(self, source_id: str):
    """
    Poll a specific email source on-demand.
    """
    try:
        from app.database import sync_session
        from app.models.source import EmailSource
        from app.services.email_service import EmailService
        from app.services.storage_service import StorageService
        from app.services.job_service import JobService
        from uuid import UUID

        with sync_session() as db:
            source = db.query(EmailSource).filter(
                EmailSource.id == UUID(source_id)
            ).first()

            if not source:
                logger.error(f"Email source {source_id} not found")
                return {"success": False, "error": "Source not found"}

            email_svc = EmailService(fernet_key=settings.fernet_key)
            storage_svc = StorageService()
            job_svc = JobService(db)

            stats = email_svc.poll_inbox(source, storage_svc, job_svc)

            source.last_polled_at = datetime.utcnow()
            source.emails_processed += stats["attachments_saved"]
            db.commit()

            logger.info(f"Manual email poll {source.email_address}: {stats}")
            return {"success": True, "data": stats}

    except Exception as e:
        logger.error(f"Email source polling failed: {e}")
        raise self.retry(exc=e, countdown=30 * (2 ** self.request.retries))
