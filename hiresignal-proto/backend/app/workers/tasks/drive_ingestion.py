"""
Celery task: Sync all active Google Drive sources periodically.

Register in celery_app.py beat_schedule:

celery_app.conf.beat_schedule = {
    "sync-drive-sources": {
        "task": "app.workers.tasks.drive_ingestion.sync_all_drive_sources",
        "schedule": 3600.0,  # 1 hour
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
    name="app.workers.tasks.drive_ingestion.sync_all_drive_sources",
    bind=True,
    max_retries=3,
)
def sync_all_drive_sources(self):
    """
    Runs every 1 hour. Syncs all active Google Drive sources.
    """
    try:
        if not settings.google_drive_api_key:
            logger.warning(
                "Google Drive API key not configured, skipping sync"
            )
            return

        from app.database import sync_session
        from app.models.source import DriveSource
        from app.services.drive_service import DriveService
        from app.services.storage_service import StorageService
        from app.services.job_service import JobService

        drive_svc = DriveService(api_key=settings.google_drive_api_key)
        storage_svc = StorageService()

        with sync_session() as db:
            sources = (
                db.query(DriveSource).filter(DriveSource.is_active == True).all()
            )
            logger.info(f"Syncing {len(sources)} active Drive sources")

            for source in sources:
                try:
                    job_svc = JobService(db)
                    stats = drive_svc.sync_folder(source, storage_svc, job_svc)

                    source.last_synced_at = datetime.utcnow()
                    source.files_synced += stats["files_downloaded"]
                    db.commit()

                    logger.info(f"Drive sync {source.label}: {stats}")

                except Exception as e:
                    logger.error(f"Drive sync failed for {source.id}: {e}")
                    db.rollback()

    except Exception as e:
        logger.error(f"Drive syncing task failed: {e}")
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))


@celery_app.task(
    name="app.workers.tasks.drive_ingestion.sync_drive_source",
    bind=True,
    max_retries=3,
)
def sync_drive_source(self, source_id: str):
    """
    Sync a specific Google Drive source on-demand.
    """
    try:
        if not settings.google_drive_api_key:
            return {"success": False, "error": "Google Drive API key not configured"}

        from app.database import sync_session
        from app.models.source import DriveSource
        from app.services.drive_service import DriveService
        from app.services.storage_service import StorageService
        from app.services.job_service import JobService
        from uuid import UUID

        with sync_session() as db:
            source = db.query(DriveSource).filter(
                DriveSource.id == UUID(source_id)
            ).first()

            if not source:
                logger.error(f"Drive source {source_id} not found")
                return {"success": False, "error": "Source not found"}

            drive_svc = DriveService(api_key=settings.google_drive_api_key)
            storage_svc = StorageService()
            job_svc = JobService(db)

            stats = drive_svc.sync_folder(source, storage_svc, job_svc)

            source.last_synced_at = datetime.utcnow()
            source.files_synced += stats["files_downloaded"]
            db.commit()

            logger.info(f"Manual Drive sync {source.label}: {stats}")
            return {"success": True, "data": stats}

    except Exception as e:
        logger.error(f"Drive sync task failed: {e}")
        raise self.retry(exc=e, countdown=30 * (2 ** self.request.retries))


@celery_app.task(
    name="app.workers.tasks.drive_ingestion.get_drive_files",
    bind=True,
)
def get_drive_files(self, source_id: str):
    """
    Preview files in a Drive folder without downloading.
    Used for the "Preview Files" button on the UI.
    """
    try:
        if not settings.google_drive_api_key:
            return {"success": False, "error": "Google Drive API key not configured"}

        from app.database import sync_session
        from app.models.source import DriveSource
        from app.services.drive_service import DriveService
        from uuid import UUID

        with sync_session() as db:
            source = db.query(DriveSource).filter(
                DriveSource.id == UUID(source_id)
            ).first()

            if not source:
                return {"success": False, "error": "Source not found"}

            drive_svc = DriveService(api_key=settings.google_drive_api_key)
            files = drive_svc.list_files(source.folder_id)

            file_list = [
                {"name": f["name"], "size": f.get("size", 0)}
                for f in files
            ]

            return {"success": True, "files": file_list, "count": len(file_list)}

    except Exception as e:
        logger.error(f"Failed to preview Drive files: {e}")
        return {"success": False, "error": str(e)}
