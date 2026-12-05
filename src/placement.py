"""Where the panel and the tray menu go, for a taskbar on any screen edge.

The panel window is anchored to the screen's top-left corner, so every
position here is a global (x, y) for its top-left corner. Pure functions:
no Qt, so they can be checked without a display.

Screen geometry is passed as (x, y, width, height).
"""

import ha_client
from constants import EDGE_MARGIN


def _clamp(value, low, high):

    return max(low, min(value, high))


def tray_origin(screen, click_x, click_y, width, height, edge, thickness):
    """Top-left of a panel or menu next to the taskbar icon that was clicked.

    The taskbar sits on `edge` with the given thickness. The window goes
    just inside the bar, centred on the click along the bar's length.
    """

    sx, sy, sw, sh = screen

    if edge == "top":

        x = click_x - width // 2
        y = sy + thickness

    elif edge == "bottom":

        x = click_x - width // 2
        y = sy + sh - thickness - height

    elif edge == "left":

        x = sx + thickness
        y = click_y - height // 2

    else:  # right

        x = sx + sw - thickness - width
        y = click_y - height // 2

    return (
        _clamp(x, sx, sx + sw - width),
        _clamp(y, sy, sy + sh - height),
    )


def position_origin(screen, name, width, height, edge, thickness):
    """Top-left of a panel at one of the nine positions.

    The side the taskbar is on keeps `thickness` clear; the other sides
    keep the normal edge margin.
    """

    sx, sy, sw, sh = screen

    vertical, horizontal = ha_client.POSITION_CODES[name]

    top_gap = thickness if edge == "top" else EDGE_MARGIN
    bottom_gap = thickness if edge == "bottom" else EDGE_MARGIN
    left_gap = thickness if edge == "left" else EDGE_MARGIN
    right_gap = thickness if edge == "right" else EDGE_MARGIN

    x = {
        "left": sx + left_gap,
        "center": sx + (sw - width) // 2,
        "right": sx + sw - width - right_gap,
    }[horizontal]

    y = {
        "top": sy + top_gap,
        "middle": sy + (sh - height) // 2,
        "bottom": sy + sh - height - bottom_gap,
    }[vertical]

    return (
        _clamp(x, sx, sx + sw - width),
        _clamp(y, sy, sy + sh - height),
    )


def default_click_point(screen, edge):
    """Where a tray click would be if the panel is opened without one.

    It is the middle of the taskbar's edge of the screen.
    """

    sx, sy, sw, sh = screen

    return {
        "top": (sx + sw // 2, sy),
        "bottom": (sx + sw // 2, sy + sh - 1),
        "left": (sx, sy + sh // 2),
        "right": (sx + sw - 1, sy + sh // 2),
    }[edge]


def detect_taskbar(screen, available):
    """(edge, thickness) of the taskbar, from the screen and its work area.

    Windows removes the taskbar from the work area, so the biggest strip
    that is missing from it is the taskbar. An auto-hiding taskbar leaves
    nothing missing; assume a bottom bar of the default height then.
    """

    sx, sy, sw, sh = screen
    ax, ay, aw, ah = available

    gaps = {
        "top": ay - sy,
        "bottom": (sy + sh) - (ay + ah),
        "left": ax - sx,
        "right": (sx + sw) - (ax + aw),
    }

    edge = max(gaps, key=gaps.get)

    if gaps[edge] <= 0:
        return ("bottom", 48)

    return (edge, gaps[edge])
