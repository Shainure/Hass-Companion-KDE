"""Layout and application constants shared by the tray and panel processes."""

# Empty means the primary screen (Windows names screens like \\.\DISPLAY1).
TARGET_SCREEN = ""

# Distance from the top edge of the screen to the panel and tray menu.
# The top bar is floating, so this must clear it. Tune for your bar.
PANEL_TOP_OFFSET = 56

# Gap from the screen edge for panel positions that are not under the bar.
EDGE_MARGIN = 20

# Width of the edge strips that start a resize.
RESIZE_BORDER = 24

MENU_WIDTH = 240

DEFAULT_WIDTH = 900
DEFAULT_HEIGHT = 650

MIN_WIDTH = 400
MIN_HEIGHT = 300

APP_NAME = "HASS Companion"
ORG_NAME = "HASS Companion"
PROFILE_NAME = "HASSCompanion"
