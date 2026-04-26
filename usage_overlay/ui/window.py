from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone

from PySide6.QtCore import QPoint, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from usage_overlay.config import (
    APP_NAME,
    COMPACT_HEIGHT,
    COMPACT_WIDTH,
    DEFAULT_POLL_INTERVAL_MS,
    EXPANDED_HEIGHT,
    EXPANDED_WIDTH,
    FUTURE_CHECK_INTERVAL_MS,
    MAX_POLL_INTERVAL_MS,
    MIN_POLL_INTERVAL_MS,
)
from usage_overlay.models import ConfidenceLevel, ConnectionState, ProviderSnapshot, SourceKind
from usage_overlay.providers.base import ProviderAdapter
from usage_overlay.ui.diagnostics import DiagnosticsDialog
from usage_overlay.ui.widgets import ElidedLabel, PillLabel
from usage_overlay.utils.formatting import human_age, human_duration
from usage_overlay.utils.persistence import AppState, AppStateStore


STATE_COLORS = {
    ConnectionState.CONNECTED: "#f1c15c",
    ConnectionState.PARTIAL: "#f1c15c",
    ConnectionState.NOT_CONNECTED: "#ff8b8b",
    ConnectionState.NOT_INSTALLED: "#a4aabc",
    ConnectionState.WAITING: "#8aa0ba",
    ConnectionState.PARSE_ERROR: "#ff8b8b",
    ConnectionState.TIMEOUT: "#ff8b8b",
}

ROW_ACCENTS = {
    "primary": "#f0a53b",
    "secondary": "#5d8dff",
}


def _metadata_timestamp(snapshot: ProviderSnapshot, key: str) -> datetime | None:
    raw_value = snapshot.metadata.get(key, "")
    if not raw_value:
        return None
    try:
        return datetime.fromtimestamp(int(raw_value), tz=timezone.utc).astimezone()
    except (TypeError, ValueError, OSError):
        return None


def _reset_in_text(reset_at: datetime | None) -> str:
    if reset_at is None:
        return "--"
    return human_duration(reset_at.astimezone(timezone.utc) - datetime.now(timezone.utc))


def _reset_at_text(reset_at: datetime | None) -> str:
    if reset_at is None:
        return "--"
    local_reset = reset_at.astimezone()
    now_local = datetime.now().astimezone()
    if local_reset.date() == now_local.date():
        return local_reset.strftime("%I:%M %p").lstrip("0")
    if local_reset.year == now_local.year:
        return local_reset.strftime("%b %d")
    return local_reset.strftime("%Y-%m-%d")


class RingIndicator(QWidget):
    def __init__(self, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._accent = QColor(accent)
        self._value = 0.0
        self.setFixedSize(26, 26)

    def set_value(self, value: float | None) -> None:
        self._value = max(0.0, min(100.0, float(value or 0.0)))
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(4, 4, self.width() - 8, self.height() - 8)

        track_pen = QPen(QColor("#413b52"), 4)
        painter.setPen(track_pen)
        painter.drawEllipse(rect)

        span_pen = QPen(self._accent, 4)
        painter.setPen(span_pen)
        painter.drawArc(rect, 90 * 16, int(-(self._value / 100.0) * 360 * 16))


class UsageRow(QFrame):
    def __init__(self, row_title: str, window_hint: str, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._accent = accent
        self.setObjectName("usageRow")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(12)

        title_container = QFrame()
        title_container.setFixedWidth(124)
        title_stack = QVBoxLayout()
        title_stack.setContentsMargins(0, 0, 0, 0)
        title_stack.setSpacing(1)
        self.title_label = QLabel(row_title)
        self.title_label.setObjectName("rowTitle")
        self.window_hint_label = QLabel(window_hint)
        self.window_hint_label.setObjectName("rowHint")
        title_stack.addWidget(self.title_label)
        title_stack.addWidget(self.window_hint_label)
        title_container.setLayout(title_stack)

        metric_row = QHBoxLayout()
        metric_row.setContentsMargins(0, 0, 0, 0)
        metric_row.setSpacing(8)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setObjectName("usageBar")
        self.percent_label = QLabel("--")
        self.percent_label.setObjectName("percentLabel")
        self.percent_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.percent_label.setFixedWidth(46)
        metric_row.addWidget(self.bar, 1)
        metric_row.addWidget(self.percent_label, 0)

        self.ring = RingIndicator(accent)

        self.reset_in_value = QLabel("--")
        self.reset_in_value.setObjectName("metricValue")
        self.reset_in_value.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.reset_in_value.setFixedWidth(58)
        self.reset_at_value = QLabel("--")
        self.reset_at_value.setObjectName("metricValue")
        self.reset_at_value.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.reset_at_value.setFixedWidth(58)

        layout.addWidget(title_container)
        layout.addLayout(metric_row, 1)
        layout.addWidget(self.ring)
        layout.addWidget(self.reset_in_value)
        layout.addWidget(self.reset_at_value)

    def set_data(self, percent: float | None, reset_at: datetime | None) -> None:
        if percent is None:
            self.percent_label.setText("--")
            self.bar.setValue(0)
            self.ring.set_value(0)
            self.reset_in_value.setText("--")
            self.reset_at_value.setText("--")
            return

        bounded_percent = max(0.0, min(100.0, percent))
        self.percent_label.setText(f"{bounded_percent:.0f}%")
        self.bar.setValue(int(round(bounded_percent)))
        self.ring.set_value(bounded_percent)
        self.reset_in_value.setText(_reset_in_text(reset_at))
        self.reset_at_value.setText(_reset_at_text(reset_at))
        self.bar.setStyleSheet(
            f"QProgressBar {{ background: rgba(255, 255, 255, 0.08); border: none; border-radius: 4px; }}"
            f"QProgressBar::chunk {{ background: {self._accent}; border-radius: 4px; }}"
        )


class OverlayWindow(QWidget):
    def __init__(
        self,
        adapters: list[ProviderAdapter],
        *,
        state_store: AppStateStore,
        smoke_test: bool = False,
    ) -> None:
        super().__init__()
        self._adapters = adapters
        self._executor = ThreadPoolExecutor(max_workers=max(2, len(adapters)))
        self._futures: dict[str, Future[ProviderSnapshot]] = {}
        self._snapshots: dict[str, ProviderSnapshot] = {}
        self._drag_offset: QPoint | None = None
        self._shutdown_started = False
        self._refresh_scheduling = False
        self._refresh_requested = False
        self._executor_shutdown = False
        self._smoke_test = smoke_test
        self._state_store = state_store
        self._state = self._state_store.load()
        self._expanded = self._state.expanded
        self._locked = self._state.locked
        self._poll_interval_ms = self._clamp_poll_interval(self._state.poll_interval_ms)
        self._selected_environment = self._state.selected_environment
        self._codex_snapshot: ProviderSnapshot | None = None

        self.setWindowTitle(APP_NAME)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._build_ui()
        self._build_shortcuts()
        self._restore_state()
        self._apply_mode(initial=True)

        self._diagnostics = DiagnosticsDialog(self)
        self._diagnostics.poll_down_button.clicked.connect(lambda: self.adjust_poll_interval(-5_000))
        self._diagnostics.poll_up_button.clicked.connect(lambda: self.adjust_poll_interval(5_000))
        self._diagnostics.poll_reset_button.clicked.connect(lambda: self.set_poll_interval(DEFAULT_POLL_INTERVAL_MS))
        self._diagnostics.lock_button.clicked.connect(self.toggle_locked)

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self.request_refresh)
        self._poll_timer.start(self._poll_interval_ms)

        self._future_timer = QTimer(self)
        self._future_timer.timeout.connect(self._collect_futures)
        self._future_timer.start(FUTURE_CHECK_INTERVAL_MS)

        self._age_timer = QTimer(self)
        self._age_timer.timeout.connect(self._refresh_relative_text)
        self._age_timer.start(1_000)

        if self._smoke_test:
            QTimer.singleShot(1_200, QApplication.instance().quit)

        QTimer.singleShot(0, self.request_refresh)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(3, 3, 3, 3)

        self.panel = QFrame()
        self.panel.setObjectName("panel")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setOffset(0, 3)
        shadow.setColor(QColor(0, 0, 0, 85))
        self.panel.setGraphicsEffect(shadow)

        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(12, 7, 12, 7)
        panel_layout.setSpacing(3)

        title_font = QFont("Bahnschrift SemiBold", 12)

        self.title_label = QLabel(APP_NAME)
        self.title_label.setFont(title_font)
        self.title_label.setObjectName("titleLabel")
        self.title_label.setFixedWidth(112)

        self.status_pill = PillLabel("Waiting")
        self.status_pill.setObjectName("statusPill")

        self.subtitle_label = ElidedLabel("Waiting for Codex usage data")
        self.subtitle_label.setObjectName("subtitleLabel")

        self.diag_button = QPushButton("Diag")
        self.diag_button.setFixedHeight(28)
        self.diag_button.clicked.connect(self.toggle_diagnostics)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setFixedHeight(28)
        self.refresh_button.clicked.connect(self.request_refresh)
        self.mode_button = QPushButton("Compact")
        self.mode_button.setFixedHeight(28)
        self.mode_button.clicked.connect(self.toggle_mode)
        self.close_button = QPushButton("X")
        self.close_button.clicked.connect(self.close)
        self.close_button.setObjectName("closeButton")
        self.close_button.setFixedSize(28, 28)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(7)
        header_row.addWidget(self.title_label)
        header_row.addWidget(self.status_pill)
        header_row.addWidget(self.subtitle_label, 1)
        header_row.addWidget(self.diag_button)
        header_row.addWidget(self.refresh_button)
        header_row.addWidget(self.mode_button)
        header_row.addWidget(self.close_button)

        self.usage_surface = QFrame()
        self.usage_surface.setObjectName("usageSurface")
        usage_layout = QVBoxLayout(self.usage_surface)
        usage_layout.setContentsMargins(12, 4, 12, 5)
        usage_layout.setSpacing(3)

        column_header_row = QHBoxLayout()
        column_header_row.setContentsMargins(0, 0, 0, 0)
        column_header_row.setSpacing(12)
        self.spacer_label = QLabel("")
        self.spacer_label.setFixedWidth(124)
        self.used_header = QLabel("SESSION USED")
        self.used_header.setObjectName("columnHeader")
        self.ring_header = QLabel("")
        self.ring_header.setFixedWidth(26)
        self.resets_in_header = QLabel("RESETS IN")
        self.resets_in_header.setObjectName("columnHeader")
        self.resets_in_header.setFixedWidth(58)
        self.resets_at_header = QLabel("RESETS AT")
        self.resets_at_header.setObjectName("columnHeader")
        self.resets_at_header.setFixedWidth(58)
        column_header_row.addWidget(self.spacer_label)
        column_header_row.addWidget(self.used_header, 1)
        column_header_row.addWidget(self.ring_header)
        column_header_row.addWidget(self.resets_in_header)
        column_header_row.addWidget(self.resets_at_header)

        self.primary_row = UsageRow("CURRENT SESSION", "5h window", ROW_ACCENTS["primary"])
        self.secondary_row = UsageRow("WEEKLY LIMIT", "7d window", ROW_ACCENTS["secondary"])

        usage_layout.addLayout(column_header_row)
        usage_layout.addWidget(self.primary_row)
        usage_layout.addWidget(self.secondary_row)

        panel_layout.addLayout(header_row)
        panel_layout.addWidget(self.usage_surface)
        outer.addWidget(self.panel)

        self.setStyleSheet(
            """
            QWidget {
                color: #f2f2fa;
                font-family: "Aptos";
                font-size: 10pt;
            }
            #panel {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #1d1b2a,
                    stop:0.58 #252338,
                    stop:1 #201e2e);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 9px;
            }
            #titleLabel {
                color: #f4f1e8;
                font-size: 12.5pt;
                font-weight: 700;
            }
            #subtitleLabel {
                color: #aaa6bd;
                font-size: 8.2pt;
            }
            #usageSurface {
                background: transparent;
                border: none;
                border-radius: 0;
            }
            #columnHeader {
                color: #747087;
                font-size: 7pt;
                font-weight: 600;
            }
            #rowTitle {
                color: #c8c5d8;
                font-size: 8.8pt;
                font-weight: 600;
            }
            #rowHint {
                color: #706c83;
                font-size: 7pt;
            }
            #percentLabel {
                color: #f6f2e9;
                font-size: 12pt;
                font-weight: 700;
            }
            #metricValue {
                color: #d3cfdf;
                font-size: 8.8pt;
            }
            QPushButton {
                padding: 4px 9px;
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.08);
                background: rgba(255, 255, 255, 0.05);
                color: #eceaf6;
                font-size: 8.4pt;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
            }
            #closeButton:hover {
                background: rgba(255, 120, 120, 0.2);
            }
            """
        )

        self._apply_status_color(STATE_COLORS[ConnectionState.WAITING])

    def _build_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self.toggle_diagnostics)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.toggle_locked)

    def request_refresh(self) -> None:
        if self._shutdown_started:
            return
        self._refresh_requested = True
        self._drain_refresh_requests()

    def refresh_all(self) -> None:
        if self._shutdown_started or self._refresh_scheduling:
            return

        self._refresh_scheduling = True
        try:
            for adapter in self._adapters:
                if self._shutdown_started:
                    return
                future = self._futures.get(adapter.provider_id)
                if future is not None and not future.done():
                    continue
                submitted = self._submit_adapter_fetch(adapter)
                if submitted is not None:
                    self._futures[adapter.provider_id] = submitted
        finally:
            self._refresh_scheduling = False

    def _collect_futures(self) -> None:
        for adapter in self._adapters:
            future = self._futures.get(adapter.provider_id)
            if future is None or not future.done():
                continue
            try:
                snapshot = future.result()
            except Exception as exc:
                previous = self._snapshots.get(adapter.provider_id)
                snapshot = ProviderSnapshot(
                    provider_id=adapter.provider_id,
                    display_name=adapter.display_name,
                    connection_state=ConnectionState.PARSE_ERROR,
                    usage_text="Adapter error",
                    detail_text="Adapter failed while polling.",
                    source_kind=SourceKind.UNAVAILABLE,
                    source_label="adapter",
                    confidence_level=ConfidenceLevel.LOW,
                    refreshed_at=datetime.now().astimezone(),
                    last_successful_refresh=previous.last_successful_refresh if previous else None,
                    last_parse_result="Adapter raised unexpectedly.",
                    error_detail=str(exc),
                )

            snapshot.refreshed_at = snapshot.refreshed_at or datetime.now().astimezone()
            self._snapshots[adapter.provider_id] = snapshot
            if adapter.provider_id == "codex":
                self._codex_snapshot = snapshot
                self._render_snapshot(snapshot)
            self._futures.pop(adapter.provider_id, None)

        self._refresh_footer()
        self._refresh_diagnostics()
        self._drain_refresh_requests()

    def _refresh_relative_text(self) -> None:
        if self._codex_snapshot is not None:
            self._render_snapshot(self._codex_snapshot)
        self._refresh_footer()
        self._refresh_diagnostics()

    def _render_snapshot(self, snapshot: ProviderSnapshot) -> None:
        self.status_pill.setText(snapshot.connection_state.value)
        self._apply_status_color(STATE_COLORS.get(snapshot.connection_state, "#8aa0ba"))

        self.subtitle_label.setText(self._header_meta_text(snapshot))

        secondary_percent = self._metadata_float(snapshot, "secondary_usage_percent")
        self.primary_row.set_data(snapshot.usage_percent, _metadata_timestamp(snapshot, "primary_resets_at"))
        self.secondary_row.set_data(secondary_percent, _metadata_timestamp(snapshot, "secondary_resets_at"))

    def _header_meta_text(self, snapshot: ProviderSnapshot) -> str:
        parts: list[str] = []
        if snapshot.model:
            parts.append(snapshot.model)
        plan_text = snapshot.metadata.get("plan_type", "")
        if plan_text:
            parts.append(self._format_plan_label(plan_text))
        parts.append(self._short_age_text(snapshot.last_successful_refresh))
        return " | ".join(parts)

    def _format_plan_label(self, plan_text: str) -> str:
        normalized = plan_text.replace("_", " ").replace("-", " ").strip().lower()
        if normalized in {"prolite", "pro lite", "pro"}:
            return "Pro"
        return normalized.title() if normalized else plan_text

    def _short_age_text(self, moment: datetime | None) -> str:
        age_text = human_age(moment)
        if age_text == "just now":
            return "now"
        if age_text.endswith(" ago"):
            return age_text[:-4]
        return age_text

    def _metadata_float(self, snapshot: ProviderSnapshot, key: str) -> float | None:
        raw_value = snapshot.metadata.get(key, "")
        if not raw_value:
            return None
        try:
            return float(raw_value)
        except ValueError:
            return None

    def _refresh_footer(self) -> None:
        return

    def toggle_mode(self) -> None:
        self._expanded = not self._expanded
        self._apply_mode()
        self._save_state()

    def toggle_diagnostics(self) -> None:
        if self._diagnostics.isVisible():
            self._diagnostics.hide()
            return
        self._refresh_diagnostics()
        self._diagnostics.show()
        self._diagnostics.raise_()
        self._diagnostics.activateWindow()

    def toggle_locked(self) -> None:
        self._locked = not self._locked
        self._refresh_footer()
        self._refresh_diagnostics()
        self._save_state()

    def adjust_poll_interval(self, delta_ms: int) -> None:
        self.set_poll_interval(self._poll_interval_ms + delta_ms)

    def set_poll_interval(self, poll_interval_ms: int) -> None:
        self._poll_interval_ms = self._clamp_poll_interval(poll_interval_ms)
        if not self._shutdown_started:
            self._poll_timer.start(self._poll_interval_ms)
        self._refresh_footer()
        self._refresh_diagnostics()
        self._save_state()

    def _clamp_poll_interval(self, poll_interval_ms: int) -> int:
        return max(MIN_POLL_INTERVAL_MS, min(MAX_POLL_INTERVAL_MS, poll_interval_ms))

    def _apply_mode(self, *, initial: bool = False) -> None:
        self.mode_button.setText("Compact" if self._expanded else "Expand")

        width = EXPANDED_WIDTH if self._expanded else COMPACT_WIDTH
        height = EXPANDED_HEIGHT if self._expanded else COMPACT_HEIGHT
        previous_top_left = self.geometry().topLeft()
        self.setMinimumSize(width, height)
        self.resize(width, height)
        if not initial:
            self.move(previous_top_left)

    def mousePressEvent(self, event) -> None:
        if self._locked:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._locked:
            return
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        self._save_state()
        event.accept()

    def closeEvent(self, event) -> None:
        self._begin_shutdown()
        self._save_state()
        self._diagnostics.close()
        super().closeEvent(event)

    def _restore_state(self) -> None:
        self._expanded = self._state.expanded
        self._locked = self._state.locked
        self._selected_environment = self._state.selected_environment
        self._refresh_footer()
        if self._state.window_x is not None and self._state.window_y is not None:
            self.move(QPoint(self._state.window_x, self._state.window_y))
            return
        available = QApplication.primaryScreen().availableGeometry()
        target = available.topRight() - QPoint(EXPANDED_WIDTH + 18, -18)
        self.move(target)

    def _save_state(self) -> None:
        state = AppState(
            window_x=self.x(),
            window_y=self.y(),
            expanded=self._expanded,
            poll_interval_ms=self._poll_interval_ms,
            locked=self._locked,
            selected_page="codex",
            selected_environment=self._selected_environment,
        )
        self._state_store.save(state)

    def _refresh_diagnostics(self) -> None:
        if self._diagnostics.isVisible():
            self._diagnostics.update_content(
                self._snapshots,
                poll_interval_ms=self._poll_interval_ms,
                locked=self._locked,
            )

    def _drain_refresh_requests(self) -> None:
        if self._shutdown_started or self._refresh_scheduling or not self._refresh_requested:
            return
        if self._has_inflight_futures():
            return
        self._refresh_requested = False
        self.refresh_all()

    def _has_inflight_futures(self) -> bool:
        return any(not future.done() for future in self._futures.values())

    def _submit_adapter_fetch(self, adapter: ProviderAdapter) -> Future[ProviderSnapshot] | None:
        if self._shutdown_started or self._executor_shutdown:
            return None
        try:
            return self._executor.submit(adapter.fetch)
        except RuntimeError:
            if self._shutdown_started or self._executor_shutdown:
                return None
            raise

    def _begin_shutdown(self) -> None:
        if self._shutdown_started:
            return
        self._shutdown_started = True
        self._stop_async_activity()
        self._shutdown_executor()

    def _stop_async_activity(self) -> None:
        for timer_name in ("_poll_timer", "_future_timer", "_age_timer"):
            timer = getattr(self, timer_name, None)
            if timer is not None:
                timer.stop()

    def _shutdown_executor(self) -> None:
        if self._executor_shutdown:
            return
        self._executor_shutdown = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _apply_status_color(self, color: str) -> None:
        self.status_pill.setStyleSheet(
            f"background-color: {color}; color: #1b1624; border-radius: 9px; padding: 2px 9px; font-weight: 700; font-size: 8.4pt;"
        )
