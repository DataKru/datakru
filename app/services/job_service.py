from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.job import Job, JobArtifact, JobLog


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JobService:
  def __init__(self, db: Session):
    self.db = db

  def create_job(
    self,
    *,
    user_id: int,
    job_type: str,
    parameters: Dict[str, Any],
    triggered_by: str = "api",
    parent_job_id: Optional[str] = None,
  ) -> Job:
    job = Job(
      job_id=str(uuid.uuid4()),
      job_type=job_type,
      status="pending",
      user_id=user_id,
      parameters=parameters or {},
      triggered_by=triggered_by,
      parent_job_id=parent_job_id,
    )
    self.db.add(job)
    self.db.commit()
    self.db.refresh(job)
    self.append_log(job.job_id, "info", f"Job created ({job_type})")
    return job

  def get_job_for_user(self, job_id: str, user_id: int) -> Optional[Job]:
    return (
      self.db.query(Job)
      .options(joinedload(Job.artifacts), joinedload(Job.logs))
      .filter(Job.job_id == job_id, Job.user_id == user_id)
      .first()
    )

  def list_jobs_for_user(
    self,
    user_id: int,
    *,
    job_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
  ) -> tuple[List[Job], int]:
    query = self.db.query(Job).filter(Job.user_id == user_id)
    if job_type:
      query = query.filter(Job.job_type == job_type)
    if status:
      query = query.filter(Job.status == status)
    total = query.count()
    jobs = (
      query.options(joinedload(Job.artifacts))
      .order_by(Job.created_at.desc())
      .offset(offset)
      .limit(limit)
      .all()
    )
    return jobs, total

  def append_log(self, job_id: str, level: str, message: str) -> None:
    self.db.add(JobLog(job_id=job_id, level=level, message=message))
    self.db.commit()

  def set_progress(self, job_id: str, message: str) -> None:
    job = self.db.query(Job).filter(Job.job_id == job_id).first()
    if not job:
      return
    job.progress_message = message[:255]
    self.db.commit()

  def mark_running(self, job_id: str) -> None:
    job = self.db.query(Job).filter(Job.job_id == job_id).first()
    if not job:
      return
    job.status = "running"
    job.started_at = _utcnow()
    self.db.commit()
    self.append_log(job_id, "info", "Job started")

  def add_artifact(
    self,
    job_id: str,
    *,
    name: str,
    kind: str,
    uri: str,
    media_type: Optional[str] = None,
  ) -> None:
    self.db.add(
      JobArtifact(
        job_id=job_id,
        name=name,
        kind=kind,
        uri=uri,
        media_type=media_type,
      )
    )
    self.db.commit()

  def mark_succeeded(self, job_id: str, result_summary: Dict[str, Any]) -> None:
    job = self.db.query(Job).filter(Job.job_id == job_id).first()
    if not job:
      return
    completed = _utcnow()
    job.status = "succeeded"
    job.completed_at = completed
    job.result_summary = result_summary
    if job.started_at:
      started = job.started_at
      if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
      job.duration_seconds = (completed - started).total_seconds()
    self.db.commit()
    self.append_log(job_id, "info", "Job completed successfully")

  def mark_failed(self, job_id: str, error_message: str) -> None:
    job = self.db.query(Job).filter(Job.job_id == job_id).first()
    if not job:
      return
    completed = _utcnow()
    job.status = "failed"
    job.completed_at = completed
    job.error_message = error_message
    if job.started_at:
      started = job.started_at
      if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
      job.duration_seconds = (completed - started).total_seconds()
    self.db.commit()
    self.append_log(job_id, "error", error_message)

  def list_logs(self, job_id: str, user_id: int) -> List[JobLog]:
    job = self.get_job_for_user(job_id, user_id)
    if not job:
      return []
    return (
      self.db.query(JobLog)
      .filter(JobLog.job_id == job_id)
      .order_by(JobLog.created_at.asc())
      .all()
    )

  def list_artifacts(self, job_id: str, user_id: int) -> List[JobArtifact]:
    job = self.get_job_for_user(job_id, user_id)
    if not job:
      return []
    return (
      self.db.query(JobArtifact)
      .filter(JobArtifact.job_id == job_id)
      .order_by(JobArtifact.created_at.asc())
      .all()
    )
