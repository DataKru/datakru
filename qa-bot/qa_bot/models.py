from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class StepStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    SKIP = "skip"
    WARN = "warn"


@dataclass
class StepResult:
    id: str
    layer: str
    status: StepStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    screenshot: str | None = None


@dataclass
class RunReport:
    pack_name: str
    base_url: str
    steps: list[StepResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for s in self.steps if s.status == StepStatus.PASS)

    @property
    def failed(self) -> int:
        return sum(1 for s in self.steps if s.status == StepStatus.FAIL)

    def to_markdown(self) -> str:
        lines = [
            f"# DataKru QA report — {self.pack_name}",
            f"Target: `{self.base_url}`",
            f"**{self.passed} passed**, **{self.failed} failed**, {len(self.steps)} total",
            "",
            "| Layer | Step | Status | Message |",
            "|-------|------|--------|---------|",
        ]
        for s in self.steps:
            lines.append(f"| {s.layer} | {s.id} | {s.status.value} | {s.message[:120]} |")
        return "\n".join(lines) + "\n"
