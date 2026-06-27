"""
Create unified job tables (jobs, job_logs, job_artifacts).

Usage:
    python migrations/create_job_tables.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, engine
from app.models.job import Job, JobArtifact, JobLog
from app.models.user import User  # noqa: F401 — ensure users table is known to metadata


def create_job_tables():
    print("Creating job tables...")
    # Create in dependency order (jobs first, then children referencing jobs.job_id).
    Job.__table__.create(bind=engine, checkfirst=True)
    JobLog.__table__.create(bind=engine, checkfirst=True)
    JobArtifact.__table__.create(bind=engine, checkfirst=True)
    print("Done: jobs, job_logs, job_artifacts")


if __name__ == "__main__":
    create_job_tables()
