from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Codex Usage"
APP_ORG = "LocalTools"
DEFAULT_POLL_INTERVAL_MS = 15_000
MIN_POLL_INTERVAL_MS = 5_000
MAX_POLL_INTERVAL_MS = 120_000
FUTURE_CHECK_INTERVAL_MS = 250
COMMAND_TIMEOUT_SECONDS = 4.0
COMPACT_WIDTH = 545
EXPANDED_WIDTH = 545
COMPACT_HEIGHT = 130
EXPANDED_HEIGHT = 130

USER_HOME = Path.home()
CODEX_DIR = USER_HOME / ".codex"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_DATA_DIR = PROJECT_ROOT / ".overlay_state"
APP_STATE_PATH = APP_DATA_DIR / "state.json"


@dataclass(frozen=True)
class CommandCandidate:
    label: str
    args: tuple[str, ...]


CODEX_COMMAND_CANDIDATES = (
    CommandCandidate("codex status --json", ("codex", "status", "--json")),
    CommandCandidate("codex status", ("codex", "status")),
    CommandCandidate("codex /status", ("codex", "/status")),
    CommandCandidate("codex --version", ("codex", "--version")),
)
