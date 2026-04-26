from __future__ import annotations

import unittest

from usage_overlay.models import ConfidenceLevel, ConnectionState, ProviderSnapshot, SourceKind
from usage_overlay.ui.presentation import progress_rows, proxy_badge_text, show_progress, usage_primary_text


class PresentationTests(unittest.TestCase):
    def test_true_percentage_snapshot_shows_progress_without_proxy_badge(self) -> None:
        snapshot = ProviderSnapshot(
            provider_id="codex",
            display_name="Codex",
            connection_state=ConnectionState.CONNECTED,
            usage_percent=23.0,
            usage_text="23% used (5h)",
            source_kind=SourceKind.TRUE_PERCENTAGE,
            source_label="local session log",
            confidence_level=ConfidenceLevel.HIGH,
            is_true_percentage=True,
        )

        self.assertTrue(show_progress(snapshot))
        self.assertIsNone(proxy_badge_text(snapshot))
        self.assertEqual(usage_primary_text(snapshot), "23% used (5h)")
        self.assertEqual(progress_rows(snapshot), [("usage", 23.0)])

    def test_true_percentage_snapshot_can_expose_weekly_bar(self) -> None:
        snapshot = ProviderSnapshot(
            provider_id="codex",
            display_name="Codex",
            connection_state=ConnectionState.CONNECTED,
            usage_percent=65.0,
            usage_text="65% used (5h) | 63% used (7d)",
            source_kind=SourceKind.TRUE_PERCENTAGE,
            source_label="local session log",
            confidence_level=ConfidenceLevel.HIGH,
            is_true_percentage=True,
            metadata={
                "primary_window_label": "5h",
                "secondary_window_label": "7d",
                "secondary_usage_percent": "63.0",
            },
        )

        self.assertEqual(progress_rows(snapshot), [("5h", 65.0), ("7d", 63.0)])

    def test_proxy_snapshot_gets_proxy_badge_and_no_progress(self) -> None:
        snapshot = ProviderSnapshot(
            provider_id="example",
            display_name="Example Provider",
            connection_state=ConnectionState.CONNECTED,
            usage_text="activity proxy",
            source_kind=SourceKind.PROXY,
            source_label="proxy source",
            confidence_level=ConfidenceLevel.MEDIUM,
            is_true_percentage=False,
        )

        self.assertFalse(show_progress(snapshot))
        self.assertEqual(proxy_badge_text(snapshot), "proxy")
        self.assertIn("proxy", usage_primary_text(snapshot))
        self.assertEqual(progress_rows(snapshot), [])
