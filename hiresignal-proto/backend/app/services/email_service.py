"""
EmailService — IMAP-based resume ingestion.

Supports: Gmail (App Password), Outlook (IMAP), any generic IMAP server.
For Gmail: HR must generate an App Password from Google Account → Security → App Passwords.
For Outlook: IMAP must be enabled in Outlook settings.

Flow:
1. Connect via IMAP SSL
2. Search UNSEEN emails with subject matching keywords
3. For each match: extract PDF/DOCX/TXT attachments
4. Validate file type and size
5. Save to local storage under tenant/email_source/job_id/
6. Queue screening tasks for each attachment
7. Mark email as READ (do not delete)
8. Update last_polled_at and emails_processed counter
"""

import imaplib
import email
import io
import ssl
import logging
from email.header import decode_header
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

ALLOWED_ATTACHMENT_EXTS = {".pdf", ".docx", ".doc", ".txt"}
MAX_ATTACHMENT_SIZE = 10 * 1024 * 1024  # 10MB per attachment


class EmailService:
    """Service for IMAP-based email resume ingestion"""

    def __init__(self, fernet_key: str):
        """Initialize with encryption key for password storage"""
        if isinstance(fernet_key, str):
            fernet_key = fernet_key.encode()
        try:
            self.fernet = Fernet(fernet_key)
        except Exception as e:
            logger.error(f"Failed to initialize Fernet with key: {e}")
            raise ValueError("Invalid Fernet key provided")

    def encrypt_password(self, password: str) -> str:
        """Encrypt a password for secure storage"""
        try:
            encrypted = self.fernet.encrypt(password.encode())
            return encrypted.decode()
        except Exception as e:
            logger.error(f"Password encryption failed: {e}")
            raise

    def decrypt_password(self, encrypted: str) -> str:
        """Decrypt a stored password"""
        try:
            decrypted = self.fernet.decrypt(encrypted.encode())
            return decrypted.decode()
        except InvalidToken:
            logger.error("Failed to decrypt password - token invalid")
            raise ValueError("Password decryption failed - corrupted or wrong key")
        except Exception as e:
            logger.error(f"Password decryption failed: {e}")
            raise

    def test_connection(self, host: str, port: int, email_addr: str, password: str) -> Dict:
        """Test IMAP credentials before saving. Returns {success, error}."""
        try:
            context = ssl.create_default_context()
            with imaplib.IMAP4_SSL(host, port, ssl_context=context, timeout=10) as imap:
                imap.login(email_addr, password)
                imap.select("INBOX")
                logger.info(f"IMAP connection test successful for {email_addr}")
                return {"success": True, "error": None}
        except imaplib.IMAP4.error as e:
            error_msg = f"IMAP auth failed: {str(e)}"
            logger.warning(error_msg)
            return {"success": False, "error": error_msg}
        except ssl.SSLError as e:
            error_msg = f"SSL connection failed: {str(e)}"
            logger.warning(error_msg)
            return {"success": False, "error": error_msg}
        except Exception as e:
            error_msg = f"Connection failed: {str(e)}"
            logger.warning(error_msg)
            return {"success": False, "error": error_msg}

    def poll_inbox(self, source, storage_service, job_service) -> Dict:
        """
        Poll inbox for new resume emails.
        Returns {emails_found, attachments_found, attachments_saved, errors}
        """
        password = self.decrypt_password(source.imap_password_encrypted)
        stats = {
            "emails_found": 0,
            "attachments_found": 0,
            "attachments_saved": 0,
            "errors": [],
        }

        try:
            context = ssl.create_default_context()
            with imaplib.IMAP4_SSL(
                source.imap_host, source.imap_port, ssl_context=context, timeout=30
            ) as imap:
                imap.login(source.email_address, password)
                imap.select("INBOX")

                # Build search query from keywords
                # Search for UNSEEN emails matching any keyword in subject
                all_ids = set()
                for keyword in source.subject_keywords:
                    try:
                        _, msg_ids = imap.search(
                            None, f'(UNSEEN SUBJECT "{keyword}")'
                        )
                        ids = msg_ids[0].split()
                        all_ids.update(ids)
                    except Exception as e:
                        logger.warning(
                            f"Error searching keyword '{keyword}': {e}"
                        )

                stats["emails_found"] = len(all_ids)
                logger.info(
                    f"Found {len(all_ids)} unseen emails for {source.email_address}"
                )

                for msg_id in list(all_ids):
                    try:
                        _, msg_data = imap.fetch(msg_id, "(RFC822)")
                        raw = msg_data[0][1]
                        msg = email.message_from_bytes(raw)

                        attachments = self._extract_attachments(msg)
                        stats["attachments_found"] += len(attachments)

                        for filename, content in attachments:
                            try:
                                ext = Path(filename).suffix.lower()
                                if ext not in ALLOWED_ATTACHMENT_EXTS:
                                    logger.debug(
                                        f"Skipping non-resume file: {filename}"
                                    )
                                    continue

                                if len(content) > MAX_ATTACHMENT_SIZE:
                                    stats["errors"].append(
                                        f"{filename} too large (>{MAX_ATTACHMENT_SIZE // (1024*1024)}MB), skipped"
                                    )
                                    logger.warning(
                                        f"File {filename} exceeds size limit"
                                    )
                                    continue

                                # Determine job to associate
                                job_id = source.linked_job_id
                                if not job_id:
                                    # Create auto-job named after email subject
                                    subject = self._get_subject(msg)
                                    job_id = job_service.get_or_create_auto_job(
                                        tenant_id=source.tenant_id,
                                        title=f"Email Batch: {subject[:50]}",
                                    )

                                # Save to local storage
                                key = storage_service.save_resume_sync(
                                    tenant_id=str(source.tenant_id),
                                    job_id=str(job_id),
                                    filename=filename,
                                    content=content,
                                )

                                logger.info(
                                    f"Saved resume: {filename} for job {job_id}"
                                )

                                # Queue screening task
                                from app.workers.celery_app import celery_app
                                from app.workers.tasks.screening import (
                                    process_screening_job,
                                )

                                celery_app.send_task(
                                    "app.workers.tasks.screening.process_screening_job",
                                    args=[str(job_id)],
                                    queue="default",
                                )

                                stats["attachments_saved"] += 1

                            except Exception as e:
                                stats["errors"].append(
                                    f"Error processing {filename}: {str(e)}"
                                )
                                logger.error(f"Error processing attachment: {e}")

                        # Mark email as READ
                        imap.store(msg_id, "+FLAGS", "\\Seen")

                    except Exception as e:
                        stats["errors"].append(f"Email {msg_id}: {str(e)}")
                        logger.error(f"Error processing email {msg_id}: {e}")

        except Exception as e:
            stats["errors"].append(f"Connection error: {str(e)}")
            logger.error(f"Email polling connection error: {e}")

        logger.info(f"Poll stats: {stats}")
        return stats

    def _extract_attachments(self, msg) -> List[Tuple[str, bytes]]:
        """Extract all valid attachments from email message."""
        attachments = []
        try:
            for part in msg.walk():
                if part.get_content_maintype() == "multipart":
                    continue
                if part.get("Content-Disposition") is None:
                    continue

                filename = part.get_filename()
                if not filename:
                    continue

                # Decode encoded filename
                try:
                    decoded_parts = decode_header(filename)
                    filename = "".join(
                        p.decode(enc or "utf-8") if isinstance(p, bytes) else p
                        for p, enc in decoded_parts
                    )
                except Exception as e:
                    logger.warning(f"Error decoding filename: {e}")
                    filename = part.get_filename() or "unknown"

                content = part.get_payload(decode=True)
                if content:
                    attachments.append((filename, content))
        except Exception as e:
            logger.error(f"Error extracting attachments: {e}")

        return attachments

    def _get_subject(self, msg) -> str:
        """Extract and decode email subject"""
        try:
            subject = msg.get("Subject", "Resume Application")
            if subject:
                decoded = decode_header(subject)
                return "".join(
                    p.decode(enc or "utf-8") if isinstance(p, bytes) else p
                    for p, enc in decoded
                )
        except Exception as e:
            logger.warning(f"Error decoding subject: {e}")

        return "Resume Application"
