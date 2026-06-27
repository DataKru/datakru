from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.mysql import JSON as MySQLJSON
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.types import JSON

from app.database import Base

JobJSON = JSON().with_variant(MySQLJSON, "mysql").with_variant(SQLiteJSON, "sqlite")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(36), unique=True, index=True, nullable=False)
    job_type = Column(String(64), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="pending", index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    # No self-FK: MySQL cannot add jobs.parent_job_id → jobs.job_id in the same CREATE TABLE.
    parent_job_id = Column(String(36), nullable=True, index=True)

    parameters = Column(JobJSON, nullable=False, default=dict)
    result_summary = Column(JobJSON, nullable=True)
    error_message = Column(Text, nullable=True)

    triggered_by = Column(String(32), nullable=False, default="api")
    progress_message = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Float, nullable=True)

    logs = relationship("JobLog", back_populates="job", cascade="all, delete-orphan")
    artifacts = relationship("JobArtifact", back_populates="job", cascade="all, delete-orphan")


class JobLog(Base):
    __tablename__ = "job_logs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(36), ForeignKey("jobs.job_id"), nullable=False, index=True)
    level = Column(String(16), nullable=False, default="info")
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    job = relationship("Job", back_populates="logs")


class JobArtifact(Base):
    __tablename__ = "job_artifacts"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String(36), ForeignKey("jobs.job_id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    kind = Column(String(64), nullable=False)
    uri = Column(String(1024), nullable=False)
    media_type = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    job = relationship("Job", back_populates="artifacts")
