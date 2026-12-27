"""診断。捨てたもの・疑わしいものを必ずここに残す（docs/08 5節）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: str
    severity: Severity
    message: str
    action: str
    """どう直すか。"""
    line_no: int | None = None
    source_text: str | None = None
