"""Shift workflow and run persistence."""

from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.mysql import JSON as MySQLJSON
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.types import JSON

from app.database import Base

ShiftJSON = JSON().with_variant(MySQLJSON, "mysql").with_variant(SQLiteJSON, "sqlite")


class ShiftWorkflow(Base):
    __tablename__ = "shift_workflows"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(String(36), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    goal = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="draft", index=True)
    # draft | confirmed | stale

    sales_path = Column(String(1024), nullable=True)
    inventory_path = Column(String(1024), nullable=True)

    lookback_days = Column(Integer, nullable=False, default=7)
    risk_days = Column(Integer, nullable=False, default=7)
    as_of_date = Column(String(32), nullable=True)

    mapping = Column(ShiftJSON, nullable=True)
    rules = Column(ShiftJSON, nullable=True)
    plan = Column(ShiftJSON, nullable=True)

    last_verified_run_id = Column(String(36), nullable=True, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    runs = relationship(
        "ShiftRun",
        back_populates="workflow",
        cascade="all, delete-orphan",
        foreign_keys="ShiftRun.workflow_id",
        primaryjoin="ShiftWorkflow.workflow_id==ShiftRun.workflow_id",
    )


class ShiftRun(Base):
    __tablename__ = "shift_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(36), unique=True, index=True, nullable=False)
    workflow_id = Column(String(36), ForeignKey("shift_workflows.workflow_id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    job_id = Column(String(36), nullable=True, index=True)

    inventory_path = Column(String(1024), nullable=True)
    sales_path = Column(String(1024), nullable=True)
    status = Column(String(32), nullable=False, default="pending", index=True)
    # pending | running | succeeded | failed

    brief_json = Column(ShiftJSON, nullable=True)
    diff_json = Column(ShiftJSON, nullable=True)
    quality_summary = Column(ShiftJSON, nullable=True)
    evidence = Column(ShiftJSON, nullable=True)
    error_message = Column(Text, nullable=True)

    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    workflow = relationship(
        "ShiftWorkflow",
        back_populates="runs",
        foreign_keys=[workflow_id],
        primaryjoin="ShiftRun.workflow_id==ShiftWorkflow.workflow_id",
    )
