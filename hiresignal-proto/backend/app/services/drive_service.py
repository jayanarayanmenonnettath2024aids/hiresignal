"""
DriveService — Google Drive folder resume ingestion.

Prototype approach (no OAuth required):
  - HR shares a Google Drive folder with "Anyone with the link can view"
  - System extracts folder ID from URL
  - Uses Google Drive API with API key (free, read-only)
  - Downloads all PDF/DOCX files from the folder

Setup required:
  1. Go to console.cloud.google.com
  2. Create project → Enable Google Drive API
  3. Create API Key (restrict to Drive API)
  4. Add GOOGLE_DRIVE_API_KEY to .env

URL formats supported:
  https://drive.google.com/drive/folders/FOLDER_ID
  https://drive.google.com/drive/u/0/folders/FOLDER_ID?usp=sharing
"""

import re
import logging
import requests
from pathlib import Path
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)

DRIVE_API = "https://www.googleapis.com/drive/v3"
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "text/plain",
}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


class DriveService:
    """Service for Google Drive folder resume ingestion"""

    def __init__(self, api_key: str):
        """Initialize with Google Drive API key"""
        if not api_key:
            raise ValueError(
                "Google Drive API key not configured. Set GOOGLE_DRIVE_API_KEY in .env"
            )
        self.api_key = api_key
        self.timeout = 30

    def extract_folder_id(self, url: str) -> Optional[str]:
        """Extract folder ID from various Google Drive URL formats."""
        patterns = [
            r"/folders/([a-zA-Z0-9_-]+)",
            r"id=([a-zA-Z0-9_-]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    def list_files(self, folder_id: str) -> List[Dict]:
        """List all resume files in a public Google Drive folder."""
        try:
            url = f"{DRIVE_API}/files"
            params = {
                "q": f"'{folder_id}' in parents and trashed=false",
                "fields": "files(id,name,mimeType,size)",
                "key": self.api_key,
                "pageSize": 1000,
            }

            logger.info(f"Listing files in Drive folder {folder_id}")
            r = requests.get(url, params=params, timeout=self.timeout)

            if r.status_code == 403:
                raise PermissionError(
                    "Folder is not publicly shared. HR must share folder with 'Anyone with the link'."
                )
            r.raise_for_status()

            files = r.json().get("files", [])
            logger.info(f"Found {len(files)} files in folder")

            # Filter to resume file types only
            resume_files = [
                f for f in files if f.get("mimeType") in ALLOWED_MIME_TYPES
            ]
            logger.info(f"Filtered to {len(resume_files)} resume files")

            return resume_files

        except requests.exceptions.RequestException as e:
            logger.error(f"Request error listing files: {e}")
            raise
        except Exception as e:
            logger.error(f"Error listing Drive files: {e}")
            raise

    def download_file(self, file_id: str) -> bytes:
        """Download a file from Google Drive by file ID."""
        try:
            url = f"{DRIVE_API}/files/{file_id}"
            params = {"alt": "media", "key": self.api_key}

            logger.info(f"Downloading file {file_id}")
            r = requests.get(url, params=params, timeout=60, stream=True)
            r.raise_for_status()

            content = r.content
            logger.info(f"Downloaded {len(content)} bytes for file {file_id}")

            return content

        except requests.exceptions.RequestException as e:
            logger.error(f"Request error downloading file: {e}")
            raise
        except Exception as e:
            logger.error(f"Error downloading Drive file: {e}")
            raise

    def sync_folder(self, source, storage_service, job_service) -> Dict:
        """
        Sync all files from a Drive folder into a screening job.
        Returns {files_found, files_downloaded, files_skipped, errors}
        """
        folder_id = source.folder_id
        stats = {
            "files_found": 0,
            "files_downloaded": 0,
            "files_skipped": 0,
            "errors": [],
        }

        try:
            logger.info(f"Starting Drive folder sync for {source.label}")

            files = self.list_files(folder_id)
            stats["files_found"] = len(files)

            job_id = source.linked_job_id
            if not job_id:
                job_id = job_service.get_or_create_auto_job(
                    tenant_id=source.tenant_id,
                    title=f"Drive Sync: {source.label}",
                )
                logger.info(f"Created auto-job {job_id} for Drive sync")

            for file in files:
                try:
                    file_size = int(file.get("size", 0))

                    if file_size > MAX_FILE_SIZE:
                        stats["files_skipped"] += 1
                        logger.warning(
                            f"Skipping {file['name']}: exceeds {MAX_FILE_SIZE // (1024*1024)}MB limit"
                        )
                        continue

                    content = self.download_file(file["id"])
                    key = storage_service.save_resume_sync(
                        tenant_id=str(source.tenant_id),
                        job_id=str(job_id),
                        filename=file["name"],
                        content=content,
                    )
                    logger.info(f"Saved resume: {file['name']}")
                    stats["files_downloaded"] += 1

                except Exception as e:
                    error_msg = f"{file.get('name', 'unknown')}: {str(e)}"
                    stats["errors"].append(error_msg)
                    logger.error(f"Error downloading file: {e}")

            # Queue screening
            if stats["files_downloaded"] > 0:
                from app.workers.celery_app import celery_app

                logger.info(f"Queueing screening job {job_id}")
                celery_app.send_task(
                    "app.workers.tasks.screening.process_screening_job",
                    args=[str(job_id)],
                    queue="default",
                )

        except Exception as e:
            error_msg = f"Folder sync error: {str(e)}"
            stats["errors"].append(error_msg)
            logger.error(error_msg)

        logger.info(f"Drive sync stats: {stats}")
        return stats
