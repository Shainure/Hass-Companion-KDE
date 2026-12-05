"""Place a window at global screen coordinates.

The Linux version anchored windows with layer-shell. On Windows a window
can simply be moved, so this only moves it. The panel and the tray menu
are created as frameless, always-on-top tool windows (no taskbar button),
so they stay above other applications.
"""

import ctypes
import subprocess

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

ASFW_ANY = 0xFFFFFFFF

CREATE_NO_WINDOW = 0x08000000

# Window types of the panel and the tray menu: frameless and always on top,
# and a tool window so there is no taskbar button.
PANEL_FLAGS = (
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
)

MENU_FLAGS = PANEL_FLAGS


def configure_window(
    window,
    screen,
    left_margin=0,
    top_margin=0,
    on_demand_keyboard=False,
):
    """Move a QWindow so its top-left is (left, top) from the screen's corner."""

    widget = QWidget.find(window.winId())

    geometry = screen.geometry()

    x = geometry.x() + left_margin
    y = geometry.y() + top_margin

    if widget is not None:
        widget.move(x, y)
    else:
        window.setPosition(x, y)


def allow_foreground():
    """Let another process take the foreground.

    Windows only lets the process that got the last input bring a window to
    the front. The tray process got the click or the hotkey, so it hands
    that right on. It is granted to any process, because a venv's python.exe
    starts the real interpreter as a child, so the pid Qt reports is not the
    one that owns the window.
    """

    ctypes.windll.user32.AllowSetForegroundWindow(ASFW_ANY)


def kill_process_tree(pid):
    """Kill a process and its children. The venv's python.exe and Chromium
    both start child processes that would otherwise be left behind."""

    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(int(pid))],
            capture_output=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass
