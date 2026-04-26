from __future__ import annotations

import unittest
from unittest.mock import Mock

from usage_overlay.ui.window import OverlayWindow


class DummyFuture:
    def __init__(self, *, done: bool = False) -> None:
        self._done = done

    def done(self) -> bool:
        return self._done


class ShutdownGuardTests(unittest.TestCase):
    def _make_window(self) -> OverlayWindow:
        window = OverlayWindow.__new__(OverlayWindow)
        window._adapters = []
        window._futures = {}
        window._snapshots = {}
        window._shutdown_started = False
        window._refresh_scheduling = False
        window._refresh_requested = False
        window._executor_shutdown = False
        window._executor = Mock()
        window._poll_timer = Mock()
        window._future_timer = Mock()
        window._age_timer = Mock()
        return window

    def test_submit_is_skipped_after_shutdown_starts(self) -> None:
        window = self._make_window()
        adapter = Mock()

        window._shutdown_started = True

        submitted = window._submit_adapter_fetch(adapter)

        self.assertIsNone(submitted)
        window._executor.submit.assert_not_called()

    def test_submit_swallows_runtime_error_during_shutdown(self) -> None:
        window = self._make_window()
        adapter = Mock()
        window._executor.submit.side_effect = RuntimeError("cannot schedule new futures after shutdown")
        window._shutdown_started = True

        submitted = window._submit_adapter_fetch(adapter)

        self.assertIsNone(submitted)

    def test_begin_shutdown_stops_timers_and_executor_once(self) -> None:
        window = self._make_window()

        window._begin_shutdown()
        window._begin_shutdown()

        self.assertTrue(window._shutdown_started)
        self.assertTrue(window._executor_shutdown)
        window._poll_timer.stop.assert_called_once()
        window._future_timer.stop.assert_called_once()
        window._age_timer.stop.assert_called_once()
        window._executor.shutdown.assert_called_once_with(wait=False, cancel_futures=True)

    def test_refresh_all_returns_while_scheduling_is_in_progress(self) -> None:
        window = self._make_window()
        adapter = Mock()
        adapter.provider_id = "codex"
        window._adapters = [adapter]
        window._refresh_scheduling = True

        window.refresh_all()

        window._executor.submit.assert_not_called()

    def test_request_refresh_queues_follow_up_while_future_is_running(self) -> None:
        window = self._make_window()
        window._futures = {"codex": DummyFuture(done=False)}
        window.refresh_all = Mock()

        window.request_refresh()

        self.assertTrue(window._refresh_requested)
        window.refresh_all.assert_not_called()

    def test_collecting_completed_future_drains_queued_refresh(self) -> None:
        window = self._make_window()
        window._refresh_requested = True
        window._futures = {}
        window.refresh_all = Mock()

        window._drain_refresh_requests()

        self.assertFalse(window._refresh_requested)
        window.refresh_all.assert_called_once()
