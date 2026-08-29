import sys
from pathlib import Path

from PySide6.QtCore import (
    QSettings,
    QStandardPaths,
    QUrl,
    Qt,
)
from PySide6.QtGui import (
    QAction,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QSystemTrayIcon,
)
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from layershell_bridge import configure_window


# ============================================================
# Configuration
# ============================================================

HA_URL = "https://homeassistant.example"

DEFAULT_WIDTH = 900
DEFAULT_HEIGHT = 650

MIN_WIDTH = 400
MIN_HEIGHT = 300

TARGET_SCREEN = "DP-2"

TOP_MARGIN = 20
RIGHT_MARGIN = 20

APP_NAME = "HASS Companion"
ORG_NAME = "HASS Companion"
PROFILE_NAME = "HASSCompanion"


# ============================================================
# Application
# ============================================================

app = QApplication(sys.argv)

app.setApplicationName(APP_NAME)
app.setApplicationDisplayName(APP_NAME)
app.setOrganizationName(ORG_NAME)
app.setDesktopFileName("hass-companion")
app.setQuitOnLastWindowClosed(False)


# ============================================================
# Persistent application settings
# ============================================================

settings = QSettings(
    ORG_NAME,
    APP_NAME,
)


# ============================================================
# Persistent WebEngine profile
# ============================================================

data_location = QStandardPaths.writableLocation(
    QStandardPaths.StandardLocation.AppDataLocation
)

webengine_path = Path(data_location) / "webengine"

webengine_path.mkdir(
    parents=True,
    exist_ok=True,
)

profile = QWebEngineProfile(
    PROFILE_NAME,
    app,
)

profile.setPersistentStoragePath(
    str(webengine_path)
)

profile.setCachePath(
    str(webengine_path / "cache")
)

profile.setPersistentCookiesPolicy(
    QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
)

print(
    f"WebEngine storage: {webengine_path}"
)

print(
    f"WebEngine off-the-record: "
    f"{profile.isOffTheRecord()}"
)

print(
    f"WebEngine cookies policy: "
    f"{profile.persistentCookiesPolicy()}"
)


# ============================================================
# Find target screen
# ============================================================

target_screen = None

for screen in app.screens():
    if screen.name() == TARGET_SCREEN:
        target_screen = screen
        break

if target_screen is None:
    target_screen = app.primaryScreen()

if target_screen is None:
    print(
        "ERROR: No screen available.",
        file=sys.stderr,
    )
    sys.exit(1)

print(
    f"Target screen: {target_screen.name()} "
    f"{target_screen.geometry().getRect()}"
)


# ============================================================
# Home Assistant page
# ============================================================

page = QWebEnginePage(
    profile,
)


# ============================================================
# Home Assistant window
# ============================================================

window = QWebEngineView()

window.setWindowTitle(
    "Home Assistant"
)

window.setMinimumSize(
    MIN_WIDTH,
    MIN_HEIGHT,
)

window.setPage(
    page
)


# ============================================================
# Restore saved size
# ============================================================

saved_width = settings.value(
    "window/width",
    DEFAULT_WIDTH,
    type=int,
)

saved_height = settings.value(
    "window/height",
    DEFAULT_HEIGHT,
    type=int,
)

window.resize(
    saved_width,
    saved_height,
)

print(
    f"Window size: "
    f"{window.width()}x{window.height()}"
)


# ============================================================
# Load Home Assistant
# ============================================================

window.setUrl(
    QUrl(HA_URL)
)


# ============================================================
# Create native QWindow
# ============================================================

window.winId()

qt_window = window.windowHandle()

if qt_window is None:
    print(
        "ERROR: Could not obtain QWindow handle.",
        file=sys.stderr,
    )
    sys.exit(1)


# ============================================================
# Configure LayerShellQt
# ============================================================

try:
    configure_window(
        qt_window,
        target_screen,
        top_margin=TOP_MARGIN,
        right_margin=RIGHT_MARGIN,
    )

except Exception as exc:
    print(
        f"ERROR: Could not configure LayerShellQt: {exc}",
        file=sys.stderr,
    )
    sys.exit(1)


# ============================================================
# Save window size
# ============================================================

def save_window_size():
    settings.setValue(
        "window/width",
        window.width(),
    )

    settings.setValue(
        "window/height",
        window.height(),
    )

    settings.sync()


# ============================================================
# Window visibility
# ============================================================

def show_window():
    window.show()
    window.raise_()
    window.activateWindow()


def hide_window():
    save_window_size()
    window.hide()


def toggle_window():
    if window.isVisible():
        hide_window()
    else:
        show_window()


# ============================================================
# ESC shortcut
# ============================================================

escape_shortcut = QShortcut(
    QKeySequence(Qt.Key.Key_Escape),
    window,
)

escape_shortcut.setContext(
    Qt.ShortcutContext.ApplicationShortcut
)

escape_shortcut.activated.connect(
    hide_window
)


# ============================================================
# System tray
# ============================================================

tray = QSystemTrayIcon(
    QIcon.fromTheme("computer")
)

tray.setToolTip(
    APP_NAME
)

menu = QMenu()

open_action = QAction(
    "Open Home Assistant",
    menu
)

quit_action = QAction(
    "Quit",
    menu
)

menu.addAction(
    open_action
)

menu.addSeparator()

menu.addAction(
    quit_action
)

tray.setContextMenu(
    menu
)


# ============================================================
# Tray behavior
# ============================================================

def tray_activated(reason):
    if (
        reason
        == QSystemTrayIcon.ActivationReason.Trigger
    ):
        toggle_window()


tray.activated.connect(
    tray_activated
)

open_action.triggered.connect(
    show_window
)

quit_action.triggered.connect(
    app.quit
)


# ============================================================
# Application shutdown
# ============================================================

app.aboutToQuit.connect(
    save_window_size
)


# ============================================================
# Start
# ============================================================

tray.show()

show_window()

sys.exit(
    app.exec()
)