"""Shift workflow and run persistence."""

from __future__ import annotations

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, Text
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
    # Human-readable title ("Morning stockout monitor"). NULL means "derive one from the goal"; users can rename.
    name = Column(String(120), nullable=True)
    # Soft archive: hidden from the default list, schedule paused, nothing deleted.
    archived_at = Column(DateTime(timezone=True), nullable=True)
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


class ShiftLLMUsage(Base):
    """Append-only ledger: one row per model interaction, written when the provider call happens.

    ``event_id`` is the idempotency key, so recording the same call twice can never double count it.
    ``workflow_id`` is NULL until a preview is activated (an abandoned preview keeps its real cost at user
    level). ``cost_nanousd`` is an exact integer (1e-9 USD); NULL means the price or usage was unknown.
    No foreign keys: the ledger must survive workflow or user cleanup and never block an answer.
    """

    __tablename__ = "shift_llm_usage"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, nullable=False, index=True)
    workflow_id = Column(String(36), nullable=True, index=True)
    task = Column(String(24), nullable=False)  # preview | interpret | ask | approval | scheduled
    source = Column(String(16), nullable=False)  # provider | cached | rules | failed | approval | scheduled
    used_model = Column(Integer, nullable=False, default=0)
    origin_event_id = Column(String(36), nullable=True)  # the paid call a cached response reuses
    instruction_hash = Column(String(64), nullable=True)

    provider = Column(String(32), nullable=True)
    model = Column(String(96), nullable=True)
    reasoning_effort = Column(String(16), nullable=True)
    response_id = Column(String(128), nullable=True)
    response_model = Column(String(96), nullable=True)
    selected_tool = Column(String(64), nullable=True)
    fallback_reason = Column(String(64), nullable=True)

    # Scheduled executions are rolled up: one row per workflow per day (event_id ``scheduled:<wf>:<date>``) whose
    # ``occurrences`` counts the executions, so an every-20-seconds demo schedule cannot flood the ledger.
    occurrences = Column(Integer, nullable=False, default=1, server_default="1")
    blocked_attempts = Column(Integer, nullable=False, default=0, server_default="0")  # model calls the guard refused
    attempts = Column(Integer, nullable=False, default=0)  # provider requests sent (retries included)
    retries = Column(Integer, nullable=False, default=0)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)
    reasoning_tokens = Column(Integer, nullable=True)
    cached_tokens = Column(Integer, nullable=True)
    total_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    cost_nanousd = Column(BigInteger, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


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


class ShiftNotification(Base):
    """In-app notification produced by a verified brief (e.g. "P2 has recovered").

    ``event_key`` is the idempotency key: the same event (watch x producing brief) can be inserted twice by a
    retry, a duplicate delivery or two workers, and only the first insert lands. Rows are never rewritten
    except for ``read_at``; the evidence that justified the notification is stored with it.
    """

    __tablename__ = "shift_notifications"

    id = Column(Integer, primary_key=True, index=True)
    notification_id = Column(String(36), unique=True, index=True, nullable=False)
    event_key = Column(String(255), unique=True, index=True, nullable=False)
    user_id = Column(Integer, nullable=False, index=True)
    workflow_id = Column(String(36), nullable=False, index=True)
    watch_id = Column(String(36), nullable=True, index=True)
    run_id = Column(String(36), nullable=False, index=True)  # the exact verified brief that produced it
    kind = Column(String(32), nullable=False, default="recovery")
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    evidence = Column(ShiftJSON, nullable=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


# --- JSON columns: an assignment must always be written ------------------------------------------------------
# SQLAlchemy compares the assigned JSON value with the loaded one and skips the UPDATE when they are equal.
# Code that edits a nested dict in place (``watch["paused"] = True``) and then re-assigns the container
# therefore changes the in-memory object but writes nothing - the change looks saved until the next reload.
# Treat every assignment to these columns as a real change.
from sqlalchemy import event, inspect as _sa_inspect  # noqa: E402
from sqlalchemy.orm import Session as _Session  # noqa: E402
from sqlalchemy.orm.attributes import flag_modified  # noqa: E402

_ALWAYS_PERSIST = {
    ShiftWorkflow: ("rules", "mapping", "plan"),
    ShiftRun: ("evidence", "brief_json", "diff_json", "quality_summary"),
}


def _install_assignment_tracking() -> None:
    for model, attrs in _ALWAYS_PERSIST.items():
        for attr in attrs:

            def _on_set(target, value, oldvalue, initiator, _attr=attr):
                _sa_inspect(target).info.setdefault("assigned_json", set()).add(_attr)

            event.listen(getattr(model, attr), "set", _on_set)

    @event.listens_for(_Session, "before_flush")
    def _persist_assigned_json(session, flush_context, instances):  # noqa: ARG001
        for obj in list(session.dirty):
            if not isinstance(obj, tuple(_ALWAYS_PERSIST)):
                continue
            state = _sa_inspect(obj)
            for attr in state.info.pop("assigned_json", ()):
                if attr in state.dict:
                    flag_modified(obj, attr)


_install_assignment_tracking()
