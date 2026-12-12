from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

JobType = Literal[
    "pipeline",
    "quality",
    "ml_split",
    "ml_train",
    "ml_experiment",
    "dbt_run",
    "atlas_refresh",
    "shift_stockout",
]
JobStatus = Literal["pending", "running", "succeeded", "failed", "cancelled"]


class JobCreate(BaseModel):
    job_type: JobType
    parameters: Dict[str, Any] = Field(default_factory=dict)
    run_async: bool = Field(True, description="If true, return immediately and execute in the background")
    triggered_by: Optional[str] = Field("api", description="api, voice, agent, schedule, manual")


class JobArtifactResponse(BaseModel):
    name: str
    kind: str
    uri: str
    media_type: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class JobLogResponse(BaseModel):
    level: str
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class JobResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    parameters: Dict[str, Any]
    result_summary: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    triggered_by: str
    progress_message: Optional[str] = None
    parent_job_id: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    artifacts: List[JobArtifactResponse] = Field(default_factory=list)

    class Config:
        from_attributes = True


class JobListResponse(BaseModel):
    jobs: List[JobResponse]
    total: int
