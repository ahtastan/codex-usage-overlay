from __future__ import annotations

import json
import subprocess
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

from usage_overlay.config import CODEX_COMMAND_CANDIDATES, CODEX_DIR, COMMAND_TIMEOUT_SECONDS
from usage_overlay.models import ConfidenceLevel, ConnectionState, ProviderSnapshot, SourceKind
from usage_overlay.providers.base import ProviderAdapter
from usage_overlay.providers.common import SourceObservation
from usage_overlay.utils.files import iter_jsonl, read_json
from usage_overlay.utils.formatting import human_duration, now_utc


CommandRunner = Callable[[Sequence[str], float], subprocess.CompletedProcess[str]]


class CodexAdapter(ProviderAdapter):
    provider_id = "codex"
    display_name = "Codex"

    def __init__(
        self,
        *,
        codex_dir: Path = CODEX_DIR,
        command_runner: CommandRunner | None = None,
        now_func: Callable[[], datetime] = now_utc,
    ) -> None:
        self._codex_dir = codex_dir
        self._config_path = codex_dir / "config.toml"
        self._auth_path = codex_dir / "auth.json"
        self._sessions_dir = codex_dir / "sessions"
        self._command_runner = command_runner or self._run_command
        self._now = now_func
        self._last_successful_refresh: datetime | None = None

    def fetch(self) -> ProviderSnapshot:
        attempted_at = self._now()
        if not self._codex_dir.exists():
            return ProviderSnapshot(
                provider_id=self.provider_id,
                display_name=self.display_name,
                connection_state=ConnectionState.NOT_INSTALLED,
                usage_text="Codex not installed",
                detail_text="Local Codex directory was not found.",
                source_kind=SourceKind.UNAVAILABLE,
                source_label="Unavailable",
                confidence_level=ConfidenceLevel.HIGH,
                refreshed_at=attempted_at,
                last_successful_refresh=self._last_successful_refresh,
                last_parse_result="Codex directory missing.",
            )

        cli_observation = self._read_cli_observation()
        auth_observation = self._read_auth_observation()
        config_observation = self._read_config_observation()
        session_observation = self._read_session_observation()

        active = self._select_active_observation(cli_observation, session_observation, auth_observation, config_observation)
        snapshot = self._build_snapshot(
            attempted_at=attempted_at,
            active=active,
            auth_observation=auth_observation,
            config_observation=config_observation,
            cli_observation=cli_observation,
            session_observation=session_observation,
        )

        if snapshot.source_kind is not SourceKind.UNAVAILABLE:
            self._last_successful_refresh = attempted_at
            snapshot.last_successful_refresh = attempted_at
        else:
            snapshot.last_successful_refresh = self._last_successful_refresh
        return snapshot

    def _build_snapshot(
        self,
        *,
        attempted_at: datetime,
        active: SourceObservation,
        auth_observation: SourceObservation,
        config_observation: SourceObservation,
        cli_observation: SourceObservation,
        session_observation: SourceObservation,
    ) -> ProviderSnapshot:
        model = active.model or session_observation.model or config_observation.model
        connection_state = self._derive_connection_state(active, auth_observation, cli_observation)
        error_detail = self._compose_error_detail(cli_observation, session_observation, auth_observation, config_observation)

        usage_text = active.usage_text or self._default_usage_text(connection_state, auth_observation)
        detail_text = active.detail_text or auth_observation.detail_text or config_observation.detail_text or "No additional details."

        return ProviderSnapshot(
            provider_id=self.provider_id,
            display_name=self.display_name,
            connection_state=connection_state,
            model=model,
            usage_percent=active.usage_percent if active.is_true_percentage else None,
            usage_text=usage_text,
            detail_text=detail_text,
            source_kind=active.source_kind,
            source_label=active.source_label,
            confidence_level=active.confidence_level,
            is_true_percentage=active.is_true_percentage,
            refreshed_at=attempted_at,
            last_parse_result=active.parse_result,
            error_detail=error_detail,
            metadata=dict(active.metadata),
        )

    def _select_active_observation(self, *observations: SourceObservation) -> SourceObservation:
        for observation in observations:
            if observation.is_true_percentage and observation.usage_percent is not None:
                return observation
        for observation in observations:
            if observation.source_kind is SourceKind.METADATA_ONLY and (observation.model or observation.detail_text or observation.connected is not None):
                return observation
        return SourceObservation(
            source_kind=SourceKind.UNAVAILABLE,
            source_label="Unavailable",
            confidence_level=ConfidenceLevel.LOW,
            parse_result="No usable Codex sources found.",
            detail_text="Waiting for a supported CLI output or local state.",
        )

    def _derive_connection_state(
        self,
        active: SourceObservation,
        auth_observation: SourceObservation,
        cli_observation: SourceObservation,
    ) -> ConnectionState:
        if cli_observation.parse_result.endswith("timed out."):
            return ConnectionState.TIMEOUT
        if auth_observation.connected is True:
            return ConnectionState.CONNECTED if active.source_kind is not SourceKind.UNAVAILABLE else ConnectionState.PARTIAL
        if auth_observation.connected is False:
            return ConnectionState.NOT_CONNECTED
        if active.source_kind is SourceKind.UNAVAILABLE:
            return ConnectionState.WAITING
        return ConnectionState.PARTIAL

    def _default_usage_text(self, connection_state: ConnectionState, auth_observation: SourceObservation) -> str:
        if connection_state is ConnectionState.CONNECTED and auth_observation.connected:
            return "No quota metric available"
        if connection_state is ConnectionState.NOT_CONNECTED:
            return "Not connected"
        if connection_state is ConnectionState.NOT_INSTALLED:
            return "Codex not installed"
        if connection_state is ConnectionState.TIMEOUT:
            return "Status lookup timed out"
        return "Waiting for data"

    def _compose_error_detail(self, *observations: SourceObservation) -> str | None:
        errors = [observation.error_detail for observation in observations if observation.error_detail]
        if not errors:
            return None
        return " | ".join(errors[:2])

    def _read_cli_observation(self) -> SourceObservation:
        for candidate in CODEX_COMMAND_CANDIDATES:
            try:
                completed = self._command_runner(candidate.args, COMMAND_TIMEOUT_SECONDS)
            except FileNotFoundError:
                return SourceObservation(
                    source_kind=SourceKind.UNAVAILABLE,
                    source_label="CLI",
                    confidence_level=ConfidenceLevel.HIGH,
                    parse_result="Codex CLI not found.",
                    error_detail="The codex command is not installed on PATH.",
                )
            except subprocess.TimeoutExpired:
                return SourceObservation(
                    source_kind=SourceKind.UNAVAILABLE,
                    source_label="CLI",
                    confidence_level=ConfidenceLevel.LOW,
                    parse_result=f"{candidate.label} timed out.",
                    error_detail=f"{candidate.label} did not finish in time.",
                )
            except OSError as exc:
                return SourceObservation(
                    source_kind=SourceKind.UNAVAILABLE,
                    source_label="CLI",
                    confidence_level=ConfidenceLevel.LOW,
                    parse_result=f"{candidate.label} could not be executed.",
                    error_detail=f"{candidate.label}: {exc.strerror or exc}",
                )

            stdout = (completed.stdout or "").strip()
            stderr = (completed.stderr or "").strip()
            output = stdout or stderr

            if completed.returncode == 0:
                parsed = self._parse_cli_output(candidate.label, output)
                if parsed is not None:
                    return parsed
                if stdout:
                    return SourceObservation(
                        source_kind=SourceKind.METADATA_ONLY,
                        source_label="CLI",
                        confidence_level=ConfidenceLevel.MEDIUM,
                        parse_result=f"{candidate.label} returned text but no supported status payload.",
                        detail_text=stdout,
                    )

            if "not recognized" in output.lower():
                return SourceObservation(
                    source_kind=SourceKind.UNAVAILABLE,
                    source_label="CLI",
                    confidence_level=ConfidenceLevel.HIGH,
                    parse_result="Codex CLI not found.",
                    error_detail="The codex command is not installed on PATH.",
                )

        return SourceObservation(
            source_kind=SourceKind.UNAVAILABLE,
            source_label="CLI",
            confidence_level=ConfidenceLevel.LOW,
            parse_result="No supported Codex CLI status output found.",
        )

    def _parse_cli_output(self, label: str, output: str) -> SourceObservation | None:
        if not output:
            return None
        try:
            payload = json.loads(output)
        except json.JSONDecodeError:
            payload = None

        if isinstance(payload, dict):
            model = payload.get("model") if isinstance(payload.get("model"), str) else None
            usage_percent = payload.get("usage_percent")
            usage_text = payload.get("usage_text") if isinstance(payload.get("usage_text"), str) else None
            if isinstance(usage_percent, (int, float)):
                return SourceObservation(
                    source_kind=SourceKind.TRUE_PERCENTAGE,
                    source_label="CLI",
                    confidence_level=ConfidenceLevel.HIGH,
                    parse_result=f"{label} returned structured status.",
                    detail_text="Structured CLI status was parsed.",
                    usage_text=usage_text or f"{usage_percent:.0f}% used",
                    usage_percent=float(usage_percent),
                    model=model,
                    is_true_percentage=True,
                )
            return SourceObservation(
                source_kind=SourceKind.METADATA_ONLY,
                source_label="CLI",
                confidence_level=ConfidenceLevel.MEDIUM,
                parse_result=f"{label} returned metadata without quota fields.",
                detail_text="Structured CLI output did not include a usage percentage.",
                model=model,
            )

        if label == "codex --version":
            return SourceObservation(
                source_kind=SourceKind.METADATA_ONLY,
                source_label="CLI",
                confidence_level=ConfidenceLevel.MEDIUM,
                parse_result="Codex CLI version was read successfully.",
                detail_text=output,
            )
        return None

    def _read_config_observation(self) -> SourceObservation:
        if not self._config_path.exists():
            return SourceObservation(
                source_kind=SourceKind.UNAVAILABLE,
                source_label="config.toml",
                confidence_level=ConfidenceLevel.LOW,
                parse_result="Codex config file missing.",
            )
        try:
            with self._config_path.open("rb") as handle:
                payload = tomllib.load(handle)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            return SourceObservation(
                source_kind=SourceKind.UNAVAILABLE,
                source_label="config.toml",
                confidence_level=ConfidenceLevel.LOW,
                parse_result="Codex config could not be parsed.",
                error_detail=str(exc),
            )

        model = payload.get("model")
        return SourceObservation(
            source_kind=SourceKind.METADATA_ONLY,
            source_label="config.toml",
            confidence_level=ConfidenceLevel.MEDIUM,
            parse_result="Codex config model parsed.",
            detail_text="Configured default model found." if isinstance(model, str) else "Config file parsed.",
            model=model if isinstance(model, str) else None,
        )

    def _read_auth_observation(self) -> SourceObservation:
        if not self._auth_path.exists():
            return SourceObservation(
                source_kind=SourceKind.UNAVAILABLE,
                source_label="auth.json",
                confidence_level=ConfidenceLevel.HIGH,
                parse_result="Codex auth file missing.",
                connected=False,
            )
        try:
            payload = read_json(self._auth_path)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            return SourceObservation(
                source_kind=SourceKind.UNAVAILABLE,
                source_label="auth.json",
                confidence_level=ConfidenceLevel.LOW,
                parse_result="Codex auth file could not be parsed.",
                error_detail=str(exc),
            )

        tokens = payload.get("tokens")
        account_id = tokens.get("account_id") if isinstance(tokens, dict) else None
        last_refresh_text = payload.get("last_refresh") if isinstance(payload.get("last_refresh"), str) else None
        last_refresh = self._parse_datetime(last_refresh_text) if last_refresh_text else None
        age_text = human_duration(self._now() - last_refresh) if last_refresh is not None else "unknown"

        if isinstance(account_id, str) and account_id:
            return SourceObservation(
                source_kind=SourceKind.METADATA_ONLY,
                source_label="auth.json",
                confidence_level=ConfidenceLevel.HIGH,
                parse_result="Codex auth metadata parsed.",
                detail_text=f"Signed in locally. Last token refresh seen {age_text} ago.",
                connected=True,
            )

        return SourceObservation(
            source_kind=SourceKind.METADATA_ONLY,
            source_label="auth.json",
            confidence_level=ConfidenceLevel.HIGH,
            parse_result="Codex auth file parsed but no active account was found.",
            detail_text="Auth file exists but no active account was found.",
            connected=False,
        )

    def _read_session_observation(self) -> SourceObservation:
        session_file = self._find_latest_session_file()
        if session_file is None:
            return SourceObservation(
                source_kind=SourceKind.UNAVAILABLE,
                source_label="local session log",
                confidence_level=ConfidenceLevel.LOW,
                parse_result="No Codex session log found.",
            )

        latest_token_count = None
        latest_model = None
        for entry in iter_jsonl(session_file):
            if entry.get("type") == "session_meta":
                payload = entry.get("payload")
                if isinstance(payload, dict) and isinstance(payload.get("model"), str):
                    latest_model = payload.get("model") or latest_model
            if entry.get("type") == "event_msg":
                payload = entry.get("payload")
                if isinstance(payload, dict) and payload.get("type") == "token_count":
                    latest_token_count = payload.get("rate_limits")

        if not isinstance(latest_token_count, dict):
            return SourceObservation(
                source_kind=SourceKind.METADATA_ONLY,
                source_label="local session log",
                confidence_level=ConfidenceLevel.MEDIUM,
                parse_result="Latest Codex session parsed without a quota snapshot.",
                detail_text="Latest session found, but no rate-limit event was present.",
                model=latest_model,
            )

        primary = latest_token_count.get("primary") if isinstance(latest_token_count.get("primary"), dict) else {}
        secondary = latest_token_count.get("secondary") if isinstance(latest_token_count.get("secondary"), dict) else {}
        plan_type = latest_token_count.get("plan_type") if isinstance(latest_token_count.get("plan_type"), str) else None
        primary_percent = primary.get("used_percent") if isinstance(primary.get("used_percent"), (int, float)) else None
        secondary_percent = secondary.get("used_percent") if isinstance(secondary.get("used_percent"), (int, float)) else None

        detail_parts: list[str] = []
        if plan_type:
            detail_parts.append(f"Plan {plan_type}")
        if secondary_percent is not None:
            detail_parts.append(f"7d {secondary_percent:.0f}% used")
        reset_text = self._reset_text(primary.get("resets_at"))
        if primary_percent is not None and reset_text:
            detail_parts.append(reset_text)

        if primary_percent is None:
            return SourceObservation(
                source_kind=SourceKind.METADATA_ONLY,
                source_label="local session log",
                confidence_level=ConfidenceLevel.MEDIUM,
                parse_result="Latest session log had no primary usage percentage.",
                detail_text=" | ".join(detail_parts) if detail_parts else "Session rate-limit event missing primary percentage.",
                model=latest_model,
            )

        usage_text = f"{primary_percent:.0f}% used (5h)"
        if secondary_percent is not None:
            usage_text = f"{usage_text} | {secondary_percent:.0f}% used (7d)"

        return SourceObservation(
            source_kind=SourceKind.TRUE_PERCENTAGE,
            source_label="local session log",
            confidence_level=ConfidenceLevel.HIGH,
            parse_result="Parsed Codex rate-limit snapshot from the latest session log.",
            detail_text=" | ".join(detail_parts) if detail_parts else "Local rate-limit snapshot parsed.",
            usage_text=usage_text,
            usage_percent=float(primary_percent),
            model=latest_model,
            is_true_percentage=True,
            metadata={
                "plan_type": plan_type or "",
                "primary_window_label": "5h",
                "primary_resets_at": str(int(primary["resets_at"])) if isinstance(primary.get("resets_at"), (int, float)) else "",
                "secondary_window_label": "7d" if secondary_percent is not None else "",
                "secondary_usage_percent": f"{secondary_percent:.6f}" if secondary_percent is not None else "",
                "secondary_resets_at": str(int(secondary["resets_at"])) if isinstance(secondary.get("resets_at"), (int, float)) else "",
            },
        )

    def _find_latest_session_file(self) -> Path | None:
        if not self._sessions_dir.exists():
            return None
        candidates = sorted(self._sessions_dir.rglob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
        return candidates[0] if candidates else None

    def _reset_text(self, unix_seconds: object) -> str:
        if not isinstance(unix_seconds, (int, float)):
            return ""
        reset_at = datetime.fromtimestamp(unix_seconds, tz=timezone.utc)
        return f"resets in {human_duration(reset_at - self._now())}"

    def _parse_datetime(self, value: str) -> datetime | None:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError:
            return None

    def _run_command(self, args: Sequence[str], timeout: float) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
