"""Pydantic schemas for DataKru Shift."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


REQUIRED_SALES_FIELDS = ("product_id", "sale_date", "units_sold")
REQUIRED_INVENTORY_FIELDS = ("product_id", "stock_quantity", "inventory_as_of")
ALL_CANONICAL_FIELDS = REQUIRED_SALES_FIELDS + REQUIRED_INVENTORY_FIELDS


class FieldMappingProposal(BaseModel):
    canonical: str
    label: str = ""
    source_column: Optional[str] = None
    dataset: Literal["sales", "inventory"]
    confidence: float = 0.0
    ambiguous: bool = False
    candidates: List[str] = Field(default_factory=list)
    needs_confirmation: bool = False
    plain_language: str = ""


class MappingConfirm(BaseModel):
    sales: Dict[str, str] = Field(
        default_factory=dict,
        description="canonical field → source column for sales file",
    )
    inventory: Dict[str, str] = Field(
        default_factory=dict,
        description="canonical field → source column for inventory file",
    )
    lookback_days: Optional[int] = Field(None, ge=1, le=365)
    risk_days: Optional[int] = Field(None, ge=1, le=365)
    as_of_date: Optional[str] = None


class WorkflowCreate(BaseModel):
    goal: str = Field(..., min_length=1)
    sales_path: Optional[str] = None
    inventory_path: Optional[str] = None
    use_samples: bool = False
    lookback_days: int = Field(7, ge=1, le=365)
    risk_days: int = Field(7, ge=1, le=365)
    as_of_date: Optional[str] = None


class WorkflowUpdatePaths(BaseModel):
    sales_path: Optional[str] = None
    inventory_path: Optional[str] = None


class RerunRequest(BaseModel):
    inventory_path: str
    sales_path: Optional[str] = None
    as_of_date: Optional[str] = None
    lookback_days: Optional[int] = Field(None, ge=1, le=365)
    run_async: bool = True


class RunRequest(BaseModel):
    run_async: bool = True


class PlanStep(BaseModel):
    step: str
    description: str
    tool: Optional[str] = None


class PlanResponse(BaseModel):
    matched_outcome: Optional[str] = None
    supported: bool
    summary: str
    steps: List[PlanStep] = Field(default_factory=list)
    questions: List[str] = Field(default_factory=list)


class SchemaInspectResponse(BaseModel):
    file_path: str
    columns: List[str]
    dtypes: Dict[str, str]
    sample_rows: List[Dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0


class ProposeMappingsResponse(BaseModel):
    sales: List[FieldMappingProposal]
    inventory: List[FieldMappingProposal]
    needs_confirmation: bool
    plan: PlanResponse
    as_of: Optional[Dict[str, Any]] = None
    coverage: Optional[Dict[str, Any]] = None


class QualityCheckResponse(BaseModel):
    sales: Dict[str, Any]
    inventory: Dict[str, Any]
    cross: Dict[str, Any] = Field(default_factory=dict)
    summary: Optional[Dict[str, Any]] = None
    coverage: Optional[Dict[str, Any]] = None
    snapshot: Optional[Dict[str, Any]] = None


class BriefRow(BaseModel):
    product_id: str
    stock_on_hand: Optional[float] = None
    sales_rate: Optional[float] = None
    days_remaining: Optional[float] = None
    at_risk: bool = False
    incomplete: bool = False
    sales_status: Optional[str] = None  # ok | missing | zero | invalid
    explanation: str = ""


class BriefResponse(BaseModel):
    workflow_id: str
    run_id: str
    job_id: Optional[str] = None
    status: str
    stale: bool = False
    as_of_date: Optional[str] = None
    verified_as_of_date: Optional[str] = None
    attempted_as_of_date: Optional[str] = None
    lookback_days: int = 7
    risk_days: int = 7
    lookback_start: Optional[str] = None
    lookback_end: Optional[str] = None
    rows: List[BriefRow] = Field(default_factory=list)
    quality_summary: Optional[Dict[str, Any]] = None
    diff: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    recovery_action: Optional[str] = None
    evidence: Optional[Dict[str, Any]] = None
    timeline: Optional[List[Dict[str, Any]]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    is_first_brief: bool = False
    previous_run_id: Optional[str] = None
    # Three separate facts: the run shown, the authoritative latest verified brief, the latest attempt.
    selected_run_id: Optional[str] = None
    latest_verified_run_id: Optional[str] = None
    latest_run_id: Optional[str] = None
    latest_run_status: Optional[str] = None
    is_latest_verified: bool = False


class AgentActivateRequest(BaseModel):
    instruction: str = Field(
        default=(
            "Every morning at 9, use my sales and inventory data to tell me which products "
            "could run out in the next seven days. Show me why and tell me if the data is late."
        )
    )
    sales_path: str
    inventory_path: str
    timezone: str = "Asia/Kolkata"
    schedule_type: Literal["interval", "cron_daily"] = "cron_daily"
    interval_seconds: int = Field(30, ge=5, le=86400)
    hour: Optional[int] = Field(None, ge=0, le=23)
    minute: Optional[int] = Field(None, ge=0, le=59)
    mapping: Optional[Dict[str, Dict[str, str]]] = None
    run_now: bool = True
    run_async: bool = False


class ScheduleUpdateRequest(BaseModel):
    paused: Optional[bool] = None
    enabled: Optional[bool] = None
    schedule_type: Optional[Literal["interval", "cron_daily"]] = None
    interval_seconds: Optional[int] = Field(None, ge=5, le=86400)
    hour: Optional[int] = Field(None, ge=0, le=23)
    minute: Optional[int] = Field(None, ge=0, le=59)
    timezone: Optional[str] = None
    run_now: bool = False
    run_async: bool = False


class DeliveryStatusResponse(BaseModel):
    workflow_id: str
    status: str = "idle"
    batch_id: Optional[str] = None
    sales_file: Optional[str] = None
    inventory_file: Optional[str] = None
    delivered_at: Optional[str] = None
    source: Optional[str] = None
    message: Optional[str] = None
    inbox_rel: Optional[str] = None
    blocked_reason: Optional[str] = None


class AskShiftRequest(BaseModel):
    question: str = Field(..., min_length=1)
    run_id: Optional[str] = Field(
        None,
        description="Verified brief run to answer against (the brief currently shown in the UI).",
    )
    # Explicit user approval of a watch proposal. Only this authenticated request can save a watch;
    # nothing a model returns is ever treated as approval.
    approve_watch: bool = False
    proposal_id: Optional[str] = Field(None, max_length=64)
    watch_product_id: Optional[str] = Field(None, max_length=64)
    watch_threshold_days: Optional[float] = Field(None, gt=0, le=365)


class WatchPauseRequest(BaseModel):
    paused: bool = True


class WorkflowRenameRequest(BaseModel):
    name: str


class WorkflowArchiveRequest(BaseModel):
    archived: bool = True


class NotificationReadRequest(BaseModel):
    notification_ids: Optional[List[str]] = None  # None marks every unread notification read


class ShiftRunResponse(BaseModel):
    run_id: str
    workflow_id: str
    job_id: Optional[str] = None
    status: str
    inventory_path: Optional[str] = None
    sales_path: Optional[str] = None
    brief_json: Optional[Dict[str, Any]] = None
    diff_json: Optional[Dict[str, Any]] = None
    quality_summary: Optional[Dict[str, Any]] = None
    evidence: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    verified_at: Optional[datetime] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    # Filled in by the run-list endpoint so clients need not infer them from timestamps.
    is_latest_verified: bool = False
    is_latest_attempt: bool = False

    class Config:
        from_attributes = True


class ShiftWorkflowResponse(BaseModel):
    workflow_id: str
    name: Optional[str] = None
    archived: bool = False
    summary: Optional[Dict[str, Any]] = None
    goal: str
    status: str
    sales_path: Optional[str] = None
    inventory_path: Optional[str] = None
    lookback_days: int
    risk_days: int
    as_of_date: Optional[str] = None
    as_of_needs_confirmation: bool = False
    mapping: Optional[Dict[str, Any]] = None
    rules: Optional[Dict[str, Any]] = None
    plan: Optional[Dict[str, Any]] = None
    last_verified_run_id: Optional[str] = None
    last_run_status: Optional[str] = None
    last_run_id: Optional[str] = None
    last_job_id: Optional[str] = None
    open_url: Optional[str] = None
    ui_step: Optional[str] = None
    uses_sample_data: bool = False
    created_at: datetime
    updated_at: datetime
    last_verified_brief: Optional[BriefResponse] = None

    class Config:
        from_attributes = True


class SampleLoadResponse(BaseModel):
    sales_path: str
    inventory_path: str
    fixture: str = "A"
    as_of_date: str = "2026-12-13"


class EvidenceResponse(BaseModel):
    workflow_id: str
    run_id: Optional[str] = None
    # available | recovered | unavailable: whether this run's saved files can be opened
    artifact_status: Optional[str] = None
    artifact_message: Optional[str] = None
    job_id: Optional[str] = None
    sales_path: Optional[str] = None
    inventory_path: Optional[str] = None
    mapping: Optional[Dict[str, Any]] = None
    sales_window: Optional[Dict[str, Any]] = None
    quality_artifact: Optional[str] = None
    brief_artifact: Optional[str] = None
    brief_csv: Optional[str] = None
    lineage_run_id: Optional[str] = None
    explore_url: Optional[str] = None
    lineage_url: Optional[str] = None
    lineage_sales_url: Optional[str] = None
    lineage_inventory_url: Optional[str] = None
    jobs_url: Optional[str] = None
    display: Optional[Dict[str, Any]] = None


class ResumeResponse(BaseModel):
    workflow: ShiftWorkflowResponse
    latest_run: Optional[ShiftRunResponse] = None
    brief: Optional[BriefResponse] = None
    evidence: Optional[EvidenceResponse] = None
    proposals: Optional[ProposeMappingsResponse] = None
    quality: Optional[QualityCheckResponse] = None
    delivery: Optional[DeliveryStatusResponse] = None
    blocked_attempt: Optional[Dict[str, Any]] = None
    schedule: Optional[Dict[str, Any]] = None
    timeline: Optional[List[Dict[str, Any]]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    interpreter: Optional[Dict[str, Any]] = None
    watches: Optional[List[Dict[str, Any]]] = None
    notifications: Optional[List[Dict[str, Any]]] = None

