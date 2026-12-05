import ctypes
import os
import signal
from pathlib import Path

from PySide6.QtCore import Qt

from shiboken6 import getCppPointer


# The bridge is built into the repository's root folder by install.sh.
_LIBRARY_PATH = (
    Path(__file__).resolve().parents[3]
    / "libhass_layershell.so"
)


_lib = ctypes.CDLL(
    str(_LIBRARY_PATH)
)


_lib.hass_layershell_configure.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
]

_lib.hass_layershell_configure.restype = ctypes.c_int


def configure_window(
    window,
    screen,
    left_margin=0,
    top_margin=0,
    on_demand_keyboard=False,
):
    """Anchor a QWindow top-left on a screen, offset by the margins."""

    window_ptr = getCppPointer(window)[0]
    screen_ptr = getCppPointer(screen)[0]

    result = _lib.hass_layershell_configure(
        ctypes.c_void_p(window_ptr),
        ctypes.c_void_p(screen_ptr),
        int(left_margin),
        int(top_margin),
        int(bool(on_demand_keyboard)),
    )

    if result == 1:
        raise RuntimeError(
            "LayerShellQt: invalid QWindow pointer"
        )

    if result == 2:
        raise RuntimeError(
            "LayerShellQt: could not obtain "
            "LayerShellQt::Window"
        )

    if result != 0:
        raise RuntimeError(
            "LayerShellQt: configuration failed "
            f"({result})"
        )


# Window types. The panel is an ordinary window that layer-shell then turns
# into a surface; the tray menu is a frameless tool window.
PANEL_FLAGS = Qt.WindowType.Window

MENU_FLAGS = (
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
)


def allow_foreground():
    """Wayland has no foreground lock, so there is nothing to do."""


def kill_process_tree(pid):
    """Kill a process that did not quit by itself."""

    try:
        os.kill(int(pid), signal.SIGKILL)
    except OSError:
        pass
