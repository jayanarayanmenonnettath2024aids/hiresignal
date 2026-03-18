from sqlalchemy import Column, String, Integer, TIMESTAMP, Boolean, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.sql import func
import uuid
from datetime import datetime

from app.database import Base


class EmailSource(Base):
    __tablename__ = "email_sources"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    
    label = Column(String(255), nullable=False)  # "HR Inbox - Recruitment"
    provider = Column(String(50), nullable=False)  # gmail | outlook | imap
    email_address = Column(String(255), nullable=False)
    
    imap_host = Column(String(255))  # imap.gmail.com
    imap_port = Column(Integer, default=993)
    imap_password_encrypted = Column(Text)  # encrypted with Fernet
    
    subject_keywords = Column(ARRAY(String), default=lambda: ["application", "resume", "cv", "job"])
    linked_job_id = Column(UUID(as_uuid=True), ForeignKey("screening_jobs.id", ondelete="SET NULL"), nullable=True)
    
    is_active = Column(Boolean, default=True, nullable=False)
    last_polled_at = Column(TIMESTAMP(timezone=True), nullable=True)
    emails_processed = Column(Integer, default=0, nullable=False)
    
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


class DriveSource(Base):
    __tablename__ = "drive_sources"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    
    label = Column(String(255), nullable=False)
    provider = Column(String(50), default="gdrive")  # gdrive | dropbox
    
    folder_url = Column(String(500), nullable=False)  # shared folder URL
    folder_id = Column(String(255))  # extracted folder ID
    
    linked_job_id = Column(UUID(as_uuid=True), ForeignKey("screening_jobs.id", ondelete="SET NULL"), nullable=True)
    
    is_active = Column(Boolean, default=True, nullable=False)
    last_synced_at = Column(TIMESTAMP(timezone=True), nullable=True)
    files_synced = Column(Integer, default=0, nullable=False)
    
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
