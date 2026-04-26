from __future__ import annotations

from usage_overlay.models import ConfidenceLevel, ConnectionState, ProviderSnapshot, SourceKind
from usage_overlay.utils.formatting import human_age


def usage_primary_text(snapshot: ProviderSnapshot) -> str:
    if snapshot.usage_text:
        return snapshot.usage_text
    if snapshot.is_true_percentage and snapshot.usage_percent is not None:
        return f"{snapshot.usage_percent:.0f}% used"
    if snapshot.connection_state is ConnectionState.CONNECTED:
        return "No usage metric available"
    if snapshot.connection_state is ConnectionState.NOT_CONNECTED:
        return "Not connected"
    if snapshot.connection_state is ConnectionState.NOT_INSTALLED:
        return "Not installed"
    if snapshot.connection_state is ConnectionState.TIMEOUT:
        return "Lookup timed out"
    return "Waiting for local data"


def source_badge_text(snapshot: ProviderSnapshot) -> str:
    return snapshot.source_label or "Unavailable"


def confidence_badge_text(snapshot: ProviderSnapshot) -> str:
    return f"confidence {snapshot.confidence_level.value}"


def proxy_badge_text(snapshot: ProviderSnapshot) -> str | None:
    if snapshot.source_kind is SourceKind.PROXY or (snapshot.usage_percent is not None and not snapshot.is_true_percentage):
        return "proxy"
    return None


def show_progress(snapshot: ProviderSnapshot) -> bool:
    return snapshot.is_true_percentage and snapshot.usage_percent is not None


def progress_rows(snapshot: ProviderSnapshot) -> list[tuple[str, float]]:
    if not show_progress(snapshot):
        return []

    rows: list[tuple[str, float]] = []
    primary_label = snapshot.metadata.get("primary_window_label") or "usage"
    rows.append((primary_label, float(snapshot.usage_percent or 0.0)))

    secondary_label = snapshot.metadata.get("secondary_window_label") or ""
    secondary_percent_text = snapshot.metadata.get("secondary_usage_percent") or ""
    if secondary_label and secondary_percent_text:
        try:
            rows.append((secondary_label, float(secondary_percent_text)))
        except ValueError:
            pass
    return rows


def detail_row_text(snapshot: ProviderSnapshot) -> str:
    parts: list[str] = []
    if snapshot.model:
        parts.append(snapshot.model)
    if snapshot.detail_text:
        parts.append(snapshot.detail_text)
    refresh_source = snapshot.last_successful_refresh or snapshot.refreshed_at
    if refresh_source is not None:
        parts.append(human_age(refresh_source))
    return " | ".join(parts) if parts else "-"


def connection_state_tone(snapshot: ProviderSnapshot) -> str:
    return snapshot.connection_state.value
