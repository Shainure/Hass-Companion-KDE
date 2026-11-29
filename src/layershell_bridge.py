import ctypes
from pathlib import Path

from shiboken6 import getCppPointer


_LIBRARY_PATH = (
    Path(__file__).resolve().parent.parent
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
