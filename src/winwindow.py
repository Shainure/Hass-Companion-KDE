"""Place a window at global screen coordinates.

The Linux version anchored windows with layer-shell. On Windows a window
can simply be moved, so this only moves it. The panel and the tray menu
are created as frameless, always-on-top tool windows (no taskbar button),
so they stay above other applications.
"""

from PySide6.QtWidgets import QWidget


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
