from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from usage_overlay.config import APP_NAME, APP_ORG, APP_STATE_PATH
from usage_overlay.providers import CodexAdapter
from usage_overlay.ui.window import OverlayWindow
from usage_overlay.utils.persistence import AppStateStore


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    smoke_test = "--smoke-test" in args

    app = QApplication([sys.argv[0], *[arg for arg in args if arg != "--smoke-test"]])
    app.setOrganizationName(APP_ORG)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(True)

    window = OverlayWindow(
        adapters=[CodexAdapter()],
        state_store=AppStateStore(APP_STATE_PATH),
        smoke_test=smoke_test,
    )
    app.aboutToQuit.connect(window._begin_shutdown)
    window.show()

    return app.exec()
