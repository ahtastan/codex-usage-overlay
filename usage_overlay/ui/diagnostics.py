from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QPlainTextEdit, QVBoxLayout, QWidget

from usage_overlay.models import ProviderSnapshot
from usage_overlay.utils.formatting import human_age


class DiagnosticsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Overlay Diagnostics")
        self.resize(640, 360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.summary_label = QLabel("Diagnostics")
        self.summary_label.setObjectName("diagnosticsSummary")

        self.text_box = QPlainTextEdit()
        self.text_box.setReadOnly(True)
        self.text_box.setFont(QFont("Cascadia Mono", 9))

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(8)

        self.poll_down_button = QPushButton("-5s")
        self.poll_up_button = QPushButton("+5s")
        self.poll_reset_button = QPushButton("Reset Poll")
        self.lock_button = QPushButton("Toggle Lock")

        controls.addWidget(self.poll_down_button)
        controls.addWidget(self.poll_up_button)
        controls.addWidget(self.poll_reset_button)
        controls.addStretch(1)
        controls.addWidget(self.lock_button)

        layout.addWidget(self.summary_label)
        layout.addWidget(self.text_box)
        layout.addLayout(controls)

    def update_content(
        self,
        snapshots: dict[str, ProviderSnapshot],
        *,
        poll_interval_ms: int,
        locked: bool,
    ) -> None:
        self.summary_label.setText(
            f"Poll {poll_interval_ms // 1000}s | drag {'locked' if locked else 'unlocked'} | Ctrl+D closes"
        )
        lines: list[str] = []
        for snapshot in snapshots.values():
            lines.extend(
                [
                    f"[{snapshot.display_name}]",
                    f"state: {snapshot.connection_state.value}",
                    f"source: {snapshot.source_label} ({snapshot.source_kind.value})",
                    f"confidence: {snapshot.confidence_level.value}",
                    f"model: {snapshot.model or '-'}",
                    f"usage: {snapshot.usage_text or '-'}",
                    f"last parse: {snapshot.last_parse_result or '-'}",
                    f"last success: {human_age(snapshot.last_successful_refresh)}",
                    f"error: {snapshot.error_detail or '-'}",
                    "",
                ]
            )
        self.text_box.setPlainText("\n".join(lines).strip())
