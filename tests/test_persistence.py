from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from usage_overlay.utils.persistence import AppState, AppStateStore


class PersistenceTests(unittest.TestCase):
    def test_state_store_round_trips_overlay_settings(self) -> None:
        path = Path("C:/virtual/state.json")
        store = AppStateStore(path)
        original = AppState(
            window_x=120,
            window_y=240,
            expanded=False,
            poll_interval_ms=20000,
            locked=True,
            selected_page="codex",
            selected_environment="Local",
        )
        written_payload: dict[str, object] = {}

        def fake_write_text(_self: Path, content: str, **_kwargs) -> int:
            written_payload.update(json.loads(content))
            return len(content)

        def fake_read_text(_self: Path, **_kwargs) -> str:
            return json.dumps(written_payload)

        with (
            patch.object(Path, "mkdir", return_value=None),
            patch.object(Path, "write_text", fake_write_text),
            patch.object(Path, "read_text", fake_read_text),
            patch.object(Path, "exists", return_value=True),
        ):
            self.assertTrue(store.save(original))
            restored = store.load()

        self.assertEqual(restored.window_x, 120)
        self.assertEqual(restored.window_y, 240)
        self.assertFalse(restored.expanded)
        self.assertEqual(restored.poll_interval_ms, 20000)
        self.assertTrue(restored.locked)
        self.assertEqual(restored.selected_page, "codex")
        self.assertEqual(restored.selected_environment, "Local")
