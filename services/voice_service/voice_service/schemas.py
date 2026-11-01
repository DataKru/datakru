from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class VoiceIntent(str, Enum):
    UNKNOWN = "unknown"
    HELP = "help"
    RUN_QUALITY = "run_quality"
    RUN_PIPELINE = "run_pipeline"
    LINEAGE_LOOKUP = "lineage_lookup"
    EDA_SUMMARY = "eda_summary"
    DASHBOARD_OPEN = "dashboard_open"
    LIST_FILES = "list_files"
    LIST_JOBS = "list_jobs"
    GET_JOB_STATUS = "get_job_status"
    RUN_PLAN = "run_plan"


class PlanStep(BaseModel):
    intent: VoiceIntent = VoiceIntent.UNKNOWN
    action_name: str = ""
    entities: dict[str, Any] = Field(default_factory=dict)
    requires_confirmation: bool = False


class ParsedVoiceCommand(BaseModel):
    intent: VoiceIntent = VoiceIntent.UNKNOWN
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    raw_text: str = ""
    normalized_text: str = ""
    entities: dict[str, Any] = Field(default_factory=dict)
    missing_entities: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False
    assistant_message: str = ""
    action_name: str = ""
    steps: list[PlanStep] = Field(default_factory=list)


class TranscriptRequest(BaseModel):
    text: str = Field(..., min_length=1)
    confirm: bool = False
    resume: bool = False
    language_hint: Optional[str] = None


class VoiceActionResult(BaseModel):
    ok: bool = True
    intent: VoiceIntent = VoiceIntent.UNKNOWN
    action_name: str = ""
    message: str = ""
    transcript: str = ""
    confidence: float = 0.0
    requires_confirmation: bool = False
    request_id: Optional[str] = None
    language: Optional[str] = None
    entities: dict[str, Any] = Field(default_factory=dict)
    missing_entities: list[str] = Field(default_factory=list)
    data: Optional[dict[str, Any]] = None
    error: Optional[str] = None
