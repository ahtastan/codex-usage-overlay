from __future__ import annotations

import unittest
from datetime import datetime, timezone
from pathlib import Path

from usage_overlay.models import ConfidenceLevel, ConnectionState, SourceKind
from usage_overlay.providers.codex import CodexAdapter


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "codex"
META_FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "codex_meta"
FIXED_NOW = datetime(2026, 4, 19, 8, 46, 0, tzinfo=timezone.utc)


def missing_codex_command(*_args, **_kwargs):
    raise FileNotFoundError("codex")


class CodexAdapterTests(unittest.TestCase):
    def test_codex_session_log_is_treated_as_true_percentage(self) -> None:
        snapshot = CodexAdapter(
            codex_dir=FIXTURE_ROOT,
            command_runner=missing_codex_command,
            now_func=lambda: FIXED_NOW,
        ).fetch()

        self.assertEqual(snapshot.connection_state, ConnectionState.CONNECTED)
        self.assertEqual(snapshot.source_kind, SourceKind.TRUE_PERCENTAGE)
        self.assertTrue(snapshot.is_true_percentage)
        self.assertEqual(snapshot.source_label, "local session log")
        self.assertEqual(snapshot.confidence_level, ConfidenceLevel.HIGH)
        self.assertEqual(snapshot.usage_percent, 23.0)
        self.assertIn("5h", snapshot.usage_text or "")
        self.assertEqual(snapshot.model, "gpt-5.4")

    def test_codex_falls_back_to_auth_metadata_without_presenting_fake_percentage(self) -> None:
        snapshot = CodexAdapter(
            codex_dir=META_FIXTURE_ROOT,
            command_runner=missing_codex_command,
            now_func=lambda: FIXED_NOW,
        ).fetch()

        self.assertEqual(snapshot.source_kind, SourceKind.METADATA_ONLY)
        self.assertFalse(snapshot.is_true_percentage)
        self.assertIsNone(snapshot.usage_percent)
        self.assertEqual(snapshot.source_label, "auth.json")
        self.assertEqual(snapshot.connection_state, ConnectionState.CONNECTED)
