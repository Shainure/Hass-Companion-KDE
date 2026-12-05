"""Shared set-up for the tests: puts src/ on the path and keeps Qt headless."""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SRC = Path(__file__).resolve().parent.parent / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


_app = None


def qt_app():
    """One QGuiApplication for the whole run (some Qt classes need one)."""

    global _app

    from PySide6.QtGui import QGuiApplication

    if _app is None:
        _app = QGuiApplication.instance() or QGuiApplication([])

    return _app
