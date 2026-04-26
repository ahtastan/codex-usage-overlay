from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class ConnectionState(str, Enum):
    CONNECTED = "Connected"
    PARTIAL = "Partial"
    NOT_CONNECTED = "Not connected"
    NOT_INSTALLED = "Not installed"
    WAITING = "Waiting"
    PARSE_ERROR = "Parse error"
    TIMEOUT = "Timeout"


class SourceKind(str, Enum):
    TRUE_PERCENTAGE = "true_percentage"
    PROXY = "proxy"
    METADATA_ONLY = "metadata_only"
    UNAVAILABLE = "unavailable"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(slots=True)
class ProviderSnapshot:
    provider_id: str
    display_name: str
    connection_state: ConnectionState
    model: str | None = None
    usage_percent: float | None = None
    usage_text: str | None = None
    detail_text: str | None = None
    source_kind: SourceKind = SourceKind.UNAVAILABLE
    source_label: str = "Unavailable"
    confidence_level: ConfidenceLevel = ConfidenceLevel.LOW
    is_true_percentage: bool = False
    refreshed_at: datetime | None = None
    last_successful_refresh: datetime | None = None
    last_parse_result: str | None = None
    error_detail: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class ProviderUpdate:
    snapshot: ProviderSnapshot
    started_at: datetime
    finished_at: datetime
