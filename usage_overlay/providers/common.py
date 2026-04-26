from __future__ import annotations

from dataclasses import dataclass, field

from usage_overlay.models import ConfidenceLevel, SourceKind


@dataclass(slots=True)
class SourceObservation:
    source_kind: SourceKind
    source_label: str
    confidence_level: ConfidenceLevel
    parse_result: str
    detail_text: str | None = None
    usage_text: str | None = None
    usage_percent: float | None = None
    model: str | None = None
    is_true_percentage: bool = False
    error_detail: str | None = None
    connected: bool | None = None
    metadata: dict[str, str] = field(default_factory=dict)
