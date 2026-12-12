"""
Sources router: CRUD for email and Google Drive resume sources.
Endpoints for managing automatic resume ingestion from external sources.
"""

import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from uuid import UUID

from app.database import get_db, sync_session
from app.dependencies import get_current_user, get_current_tenant_id
from app.models.source import EmailSource, DriveSource
from app.models.tenant import Tenant
from app.services.email_service import EmailService
from app.services.drive_service import DriveService
from app.services.job_service import JobService
from app.services.storage_service import StorageService
from app.config import settings
from app.workers.tasks.email_ingestion import (
    poll_email_source,
)
from app.workers.tasks.drive_ingestion import (
    sync_drive_source,
    get_drive_files,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sources", tags=["sources"])


def _default_ingestion_config() -> Dict[str, Any]:
    return {
        "mode": "hybrid",  # manual | auto | hybrid
        "manual_upload_enabled": True,
        "endpoint_ingestion_enabled": True,
        "email_ingestion_enabled": True,
        "drive_ingestion_enabled": True,
        "webhook_endpoint": "",
        "google_drive_api_key_encrypted": "",
    }


def _get_ingestion_settings(tenant: Tenant) -> Dict[str, Any]:
    tenant_settings = tenant.settings or {}
    ingestion = tenant_settings.get("ingestion") or {}
    merged = _default_ingestion_config()
    merged.update(ingestion)
    return merged


def _set_ingestion_settings(tenant: Tenant, updates: Dict[str, Any]) -> Dict[str, Any]:
    tenant_settings = dict(tenant.settings or {})
    ingestion = _get_ingestion_settings(tenant)
    ingestion.update(updates)
    tenant_settings["ingestion"] = ingestion
    tenant.settings = tenant_settings
    return ingestion


def _resolve_drive_api_key(tenant: Tenant) -> str:
    """Resolve Drive key from tenant config first, then environment fallback."""
    ingestion = _get_ingestion_settings(tenant)
    encrypted_key = (ingestion.get("google_drive_api_key_encrypted") or "").strip()
    if encrypted_key:
        email_svc = EmailService(fernet_key=settings.fernet_key)
        try:
            return email_svc.decrypt_password(encrypted_key)
        except Exception:
            logger.warning("Failed to decrypt tenant Drive key. Falling back to env key.")

    return settings.google_drive_api_key


@router.get("/config")
async def get_ingestion_config(
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Get tenant-level ingestion configuration for HR control panel."""
    with sync_session() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")

        cfg = _get_ingestion_settings(tenant)
        has_tenant_drive_key = bool((cfg.get("google_drive_api_key_encrypted") or "").strip())
        has_env_drive_key = bool((settings.google_drive_api_key or "").strip())

        return {
            "mode": cfg.get("mode", "hybrid"),
            "manual_upload_enabled": bool(cfg.get("manual_upload_enabled", True)),
            "endpoint_ingestion_enabled": bool(cfg.get("endpoint_ingestion_enabled", True)),
            "email_ingestion_enabled": bool(cfg.get("email_ingestion_enabled", True)),
            "drive_ingestion_enabled": bool(cfg.get("drive_ingestion_enabled", True)),
            "webhook_endpoint": cfg.get("webhook_endpoint", ""),
            "has_tenant_drive_api_key": has_tenant_drive_key,
            "has_env_drive_api_key": has_env_drive_key,
            "effective_drive_key_available": has_tenant_drive_key or has_env_drive_key,
        }


@router.patch("/config")
async def update_ingestion_config(
    data: dict,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Update tenant-level ingestion configuration."""
    allowed_modes = {"manual", "auto", "hybrid"}

    with sync_session() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")

        updates: Dict[str, Any] = {}

        if "mode" in data:
            mode = str(data.get("mode") or "").strip().lower()
            if mode not in allowed_modes:
                raise HTTPException(status_code=400, detail="Invalid mode. Use manual, auto, or hybrid")
            updates["mode"] = mode

        bool_fields = [
            "manual_upload_enabled",
            "endpoint_ingestion_enabled",
            "email_ingestion_enabled",
            "drive_ingestion_enabled",
        ]
        for field in bool_fields:
            if field in data:
                updates[field] = bool(data.get(field))

        if "webhook_endpoint" in data:
            updates["webhook_endpoint"] = str(data.get("webhook_endpoint") or "").strip()

        if "google_drive_api_key" in data:
            raw_key = str(data.get("google_drive_api_key") or "").strip()
            if raw_key:
                email_svc = EmailService(fernet_key=settings.fernet_key)
                updates["google_drive_api_key_encrypted"] = email_svc.encrypt_password(raw_key)

        if bool(data.get("clear_google_drive_api_key")):
            updates["google_drive_api_key_encrypted"] = ""

        cfg = _set_ingestion_settings(tenant, updates)
        db.add(tenant)
        db.commit()

        return {
            "success": True,
            "mode": cfg.get("mode", "hybrid"),
            "manual_upload_enabled": bool(cfg.get("manual_upload_enabled", True)),
            "endpoint_ingestion_enabled": bool(cfg.get("endpoint_ingestion_enabled", True)),
            "email_ingestion_enabled": bool(cfg.get("email_ingestion_enabled", True)),
            "drive_ingestion_enabled": bool(cfg.get("drive_ingestion_enabled", True)),
            "webhook_endpoint": cfg.get("webhook_endpoint", ""),
            "has_tenant_drive_api_key": bool((cfg.get("google_drive_api_key_encrypted") or "").strip()),
            "has_env_drive_api_key": bool((settings.google_drive_api_key or "").strip()),
        }


@router.post("/drive/test-key")
async def test_drive_api_key(
    data: dict,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Test Google Drive API key with an optional folder URL."""
    with sync_session() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")

        explicit_key = str(data.get("google_drive_api_key") or "").strip()
        key_to_use = explicit_key or _resolve_drive_api_key(tenant)
        if not key_to_use:
            raise HTTPException(status_code=400, detail="No Drive API key configured")

        folder_url = str(data.get("folder_url") or "").strip()
        drive_svc = DriveService(api_key=key_to_use)

        if not folder_url:
            raise HTTPException(status_code=400, detail="folder_url is required to validate Drive key access")

        folder_id = drive_svc.extract_folder_id(folder_url)
        if not folder_id:
            raise HTTPException(status_code=400, detail="Invalid Google Drive folder URL")
        files = drive_svc.list_files(folder_id)
        return {"success": True, "message": "Drive key valid", "file_count": len(files)}


# ==================== Email Source Endpoints ====================


class EmailSourceCreate:
    """Schema for creating an email source"""

    def __init__(
        self,
        label: str,
        provider: str,
        email_address: str,
        imap_host: str,
        imap_port: int,
        password: str,
        subject_keywords: Optional[List[str]] = None,
        linked_job_id: Optional[UUID] = None,
    ):
        self.label = label
        self.provider = provider
        self.email_address = email_address
        self.imap_host = imap_host
        self.imap_port = imap_port
        self.password = password
        self.subject_keywords = subject_keywords or [
            "application",
            "resume",
            "cv",
            "job",
        ]
        self.linked_job_id = linked_job_id


@router.get("/email", response_model=List[dict])
async def list_email_sources(
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List all email sources for a tenant"""
    # Note: Using async session but querying sync_session internally
    with sync_session() as sync_db:
        sources = (
            sync_db.query(EmailSource)
            .filter(EmailSource.tenant_id == tenant_id)
            .all()
        )
        return [
            {
                "id": str(source.id),
                "label": source.label,
                "provider": source.provider,
                "email_address": source.email_address,
                "is_active": source.is_active,
                "last_polled_at": source.last_polled_at.isoformat()
                if source.last_polled_at
                else None,
                "emails_processed": source.emails_processed,
                "linked_job_id": str(source.linked_job_id)
                if source.linked_job_id
                else None,
            }
            for source in sources
        ]


@router.post("/email/test")
async def test_email_connection(
    data: dict,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Test IMAP connection before creating source"""
    try:
        email_svc = EmailService(fernet_key=settings.fernet_key)
        result = email_svc.test_connection(
            host=data.get("imap_host"),
            port=data.get("imap_port", 993),
            email_addr=data.get("email_address"),
            password=data.get("password"),
        )
        return result
    except Exception as e:
        logger.error(f"Email connection test failed: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Connection test failed: {str(e)}",
        )


@router.post("/email")
async def create_email_source(
    data: dict,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Create a new email source"""
    try:
        email_svc = EmailService(fernet_key=settings.fernet_key)

        # Encrypt password
        encrypted_password = email_svc.encrypt_password(data.get("password", ""))

        with sync_session() as db:
            source = EmailSource(
                tenant_id=tenant_id,
                label=data.get("label"),
                provider=data.get("provider", "imap"),
                email_address=data.get("email_address"),
                imap_host=data.get("imap_host"),
                imap_port=data.get("imap_port", 993),
                imap_password_encrypted=encrypted_password,
                subject_keywords=data.get("subject_keywords", [
                    "application",
                    "resume",
                    "cv",
                    "job",
                ]),
                linked_job_id=data.get("linked_job_id"),
            )

            db.add(source)
            db.commit()
            db.refresh(source)

            logger.info(f"Created email source {source.id}")

            return {
                "id": str(source.id),
                "label": source.label,
                "email_address": source.email_address,
            }

    except Exception as e:
        logger.error(f"Failed to create email source: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to create email source: {str(e)}",
        )


@router.delete("/email/{source_id}")
async def delete_email_source(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Delete an email source"""
    with sync_session() as db:
        source = (
            db.query(EmailSource)
            .filter(
                and_(
                    EmailSource.id == source_id,
                    EmailSource.tenant_id == tenant_id,
                )
            )
            .first()
        )

        if not source:
            raise HTTPException(status_code=404, detail="Email source not found")

        db.delete(source)
        db.commit()

        logger.info(f"Deleted email source {source_id}")
        return {"success": True}


@router.post("/email/{source_id}/poll")
async def poll_email_source_now(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Manually trigger email source poll"""
    try:
        with sync_session() as db:
            tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if not tenant:
                raise HTTPException(status_code=404, detail="Tenant not found")
            cfg = _get_ingestion_settings(tenant)
            if not bool(cfg.get("email_ingestion_enabled", True)):
                raise HTTPException(status_code=400, detail="Email ingestion is disabled in HR settings")

            source = (
                db.query(EmailSource)
                .filter(
                    and_(
                        EmailSource.id == source_id,
                        EmailSource.tenant_id == tenant_id,
                    )
                )
                .first()
            )

            if not source:
                raise HTTPException(
                    status_code=404, detail="Email source not found"
                )

            # Queue async task
            task = poll_email_source.apply_async(
                args=[str(source_id)], queue="default"
            )

            return {
                "success": True,
                "task_id": task.id,
                "message": "Poll started",
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to poll email source: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to poll: {str(e)}",
        )


@router.patch("/email/{source_id}/toggle")
async def toggle_email_source(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Enable/disable an email source"""
    with sync_session() as db:
        source = (
            db.query(EmailSource)
            .filter(
                and_(
                    EmailSource.id == source_id,
                    EmailSource.tenant_id == tenant_id,
                )
            )
            .first()
        )

        if not source:
            raise HTTPException(status_code=404, detail="Email source not found")

        source.is_active = not source.is_active
        db.commit()

        logger.info(f"Toggled email source {source_id} to {source.is_active}")

        return {"is_active": source.is_active}


@router.get("/email/{source_id}/logs")
async def get_email_source_logs(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Get last poll stats for email source"""
    with sync_session() as db:
        source = (
            db.query(EmailSource)
            .filter(
                and_(
                    EmailSource.id == source_id,
                    EmailSource.tenant_id == tenant_id,
                )
            )
            .first()
        )

        if not source:
            raise HTTPException(status_code=404, detail="Email source not found")

        return {
            "last_polled_at": source.last_polled_at.isoformat()
            if source.last_polled_at
            else None,
            "emails_processed": source.emails_processed,
        }


# ==================== Google Drive Source Endpoints ====================


class DriveSourceCreate:
    """Schema for creating a Drive source"""

    def __init__(
        self,
        label: str,
        folder_url: str,
        linked_job_id: Optional[UUID] = None,
    ):
        self.label = label
        self.folder_url = folder_url
        self.linked_job_id = linked_job_id


@router.get("/drive", response_model=List[dict])
async def list_drive_sources(
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """List all Drive sources for a tenant"""
    with sync_session() as sync_db:
        sources = (
            sync_db.query(DriveSource)
            .filter(DriveSource.tenant_id == tenant_id)
            .all()
        )
        return [
            {
                "id": str(source.id),
                "label": source.label,
                "folder_url": source.folder_url,
                "is_active": source.is_active,
                "last_synced_at": source.last_synced_at.isoformat()
                if source.last_synced_at
                else None,
                "files_synced": source.files_synced,
                "linked_job_id": str(source.linked_job_id)
                if source.linked_job_id
                else None,
            }
            for source in sources
        ]


@router.post("/drive")
async def create_drive_source(
    data: dict,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Create a new Google Drive source"""
    try:
        with sync_session() as db:
            tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if not tenant:
                raise HTTPException(status_code=404, detail="Tenant not found")

            cfg = _get_ingestion_settings(tenant)
            if not bool(cfg.get("drive_ingestion_enabled", True)):
                raise HTTPException(status_code=400, detail="Drive ingestion is disabled in HR settings")

            drive_api_key = _resolve_drive_api_key(tenant)
            if not drive_api_key:
                raise HTTPException(
                    status_code=400,
                    detail="Google Drive API not configured. Add key in HR ingestion settings or GOOGLE_DRIVE_API_KEY in .env",
                )

            drive_svc = DriveService(api_key=drive_api_key)

            # Extract folder ID from URL
            folder_id = drive_svc.extract_folder_id(data.get("folder_url", ""))
            if not folder_id:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid Google Drive folder URL",
                )

            source = DriveSource(
                tenant_id=tenant_id,
                label=data.get("label"),
                folder_url=data.get("folder_url"),
                folder_id=folder_id,
                linked_job_id=data.get("linked_job_id"),
            )

            db.add(source)
            db.commit()
            db.refresh(source)

            logger.info(f"Created Drive source {source.id}")

            return {
                "id": str(source.id),
                "label": source.label,
                "folder_id": folder_id,
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create Drive source: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to create Drive source: {str(e)}",
        )


@router.delete("/drive/{source_id}")
async def delete_drive_source(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Delete a Google Drive source"""
    with sync_session() as db:
        source = (
            db.query(DriveSource)
            .filter(
                and_(
                    DriveSource.id == source_id,
                    DriveSource.tenant_id == tenant_id,
                )
            )
            .first()
        )

        if not source:
            raise HTTPException(status_code=404, detail="Drive source not found")

        db.delete(source)
        db.commit()

        logger.info(f"Deleted Drive source {source_id}")
        return {"success": True}


@router.post("/drive/{source_id}/sync")
async def sync_drive_source_now(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Manually trigger Drive folder sync"""
    try:
        with sync_session() as db:
            tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if not tenant:
                raise HTTPException(status_code=404, detail="Tenant not found")
            cfg = _get_ingestion_settings(tenant)
            if not bool(cfg.get("drive_ingestion_enabled", True)):
                raise HTTPException(status_code=400, detail="Drive ingestion is disabled in HR settings")

            source = (
                db.query(DriveSource)
                .filter(
                    and_(
                        DriveSource.id == source_id,
                        DriveSource.tenant_id == tenant_id,
                    )
                )
                .first()
            )

            if not source:
                raise HTTPException(status_code=404, detail="Drive source not found")

            # Queue async task
            task = sync_drive_source.apply_async(
                args=[str(source_id)], queue="default"
            )

            return {
                "success": True,
                "task_id": task.id,
                "message": "Sync started",
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to sync Drive source: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to sync: {str(e)}",
        )


@router.get("/drive/{source_id}/files")
async def preview_drive_files(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Preview files in a Drive folder before syncing"""
    try:
        with sync_session() as db:
            tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if not tenant:
                raise HTTPException(status_code=404, detail="Tenant not found")

            drive_api_key = _resolve_drive_api_key(tenant)
            if not drive_api_key:
                raise HTTPException(
                    status_code=400,
                    detail="Google Drive API not configured",
                )

            source = (
                db.query(DriveSource)
                .filter(
                    and_(
                        DriveSource.id == source_id,
                        DriveSource.tenant_id == tenant_id,
                    )
                )
                .first()
            )

            if not source:
                raise HTTPException(status_code=404, detail="Drive source not found")

            drive_svc = DriveService(api_key=drive_api_key)
            files = drive_svc.list_files(source.folder_id)

            return {
                "files": [
                    {
                        "name": f["name"],
                        "size": int(f.get("size", 0)),
                        "mimeType": f.get("mimeType"),
                    }
                    for f in files
                ],
                "count": len(files),
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to preview Drive files: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to preview files: {str(e)}",
        )


@router.patch("/drive/{source_id}/toggle")
async def toggle_drive_source(
    source_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Enable/disable a Google Drive source"""
    with sync_session() as db:
        source = (
            db.query(DriveSource)
            .filter(
                and_(
                    DriveSource.id == source_id,
                    DriveSource.tenant_id == tenant_id,
                )
            )
            .first()
        )

        if not source:
            raise HTTPException(status_code=404, detail="Drive source not found")

        source.is_active = not source.is_active
        db.commit()

        logger.info(f"Toggled Drive source {source_id} to {source.is_active}")

        return {"is_active": source.is_active}
