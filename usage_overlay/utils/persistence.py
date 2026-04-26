from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from usage_overlay.config import DEFAULT_POLL_INTERVAL_MS, MIN_POLL_INTERVAL_MS


@dataclass(slots=True)
class AppState:
    window_x: int | None = None
    window_y: int | None = None
    expanded: bool = True
    poll_interval_ms: int = DEFAULT_POLL_INTERVAL_MS
    locked: bool = False
    selected_page: str = "codex"
    selected_environment: str = "Local"


class AppStateStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> AppState:
        if not self._path.exists():
            return AppState()
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return AppState()
        return AppState(
            window_x=self._optional_int(payload.get("window_x")),
            window_y=self._optional_int(payload.get("window_y")),
            expanded=bool(payload.get("expanded", True)),
            poll_interval_ms=self._coerce_poll_interval(payload.get("poll_interval_ms")),
            locked=bool(payload.get("locked", False)),
            selected_page=self._coerce_page(payload.get("selected_page")),
            selected_environment=self._coerce_environment(payload.get("selected_environment")),
        )

    def save(self, state: AppState) -> bool:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = asdict(state)
            self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError:
            return False
        return True

    def _optional_int(self, value: object) -> int | None:
        return value if isinstance(value, int) else None

    def _coerce_poll_interval(self, value: object) -> int:
        if isinstance(value, int) and value >= MIN_POLL_INTERVAL_MS:
            return value
        return DEFAULT_POLL_INTERVAL_MS

    def _coerce_page(self, value: object) -> str:
        if value == "codex":
            return str(value)
        return "codex"

    def _coerce_environment(self, value: object) -> str:
        if value in {"Local", "WSL", "Repo-specific", "Custom"}:
            return str(value)
        return "Local"
