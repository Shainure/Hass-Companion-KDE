import sys
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QSettings,
    QStandardPaths,
    QTimer,
    QUrl,
    Qt,
)

from PySide6.QtGui import (
    QAction,
    QCursor,
    QIcon,
    QKeySequence,
    QRegion,
    QShortcut,
)

from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMenu,
    QSystemTrayIcon,
    QWidget,
)

from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
)

from PySide6.QtWebEngineWidgets import (
    QWebEngineView,
)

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

RESIZE_BORDER = 24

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
# Persistent settings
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
    "WebEngine cookies policy: "
    f"{profile.persistentCookiesPolicy()}"
)


# ============================================================
# Target screen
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

screen_geometry = target_screen.geometry()

print(
    f"Target screen: "
    f"{target_screen.name()} "
    f"{screen_geometry.getRect()}"
)


# ============================================================
# Home Assistant page
# ============================================================

page = QWebEnginePage(
    profile
)


# ============================================================
# Main window
# ============================================================

window = QWebEngineView()

window.setWindowTitle(
    "Home Assistant"
)

window.setMinimumSize(
    MIN_WIDTH,
    MIN_HEIGHT
)

window.setPage(
    page
)


# ============================================================
# Restore size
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

saved_width = max(
    MIN_WIDTH,
    saved_width,
)

saved_height = max(
    MIN_HEIGHT,
    saved_height,
)

window.resize(
    saved_width,
    saved_height,
)

print(
    "Window size: "
    f"{window.width()}x{window.height()}"
)


# ============================================================
# Load Home Assistant
# ============================================================

window.setUrl(
    QUrl(HA_URL)
)


# ============================================================
# Native window handle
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
# LayerShell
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
        "ERROR: Could not configure LayerShellQt: "
        f"{exc}",
        file=sys.stderr,
    )

    sys.exit(1)


# ============================================================
# Size indicator
# ============================================================

size_label = QLabel()

size_label.setWindowFlags(
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
)

size_label.setAttribute(
    Qt.WidgetAttribute.WA_TransparentForMouseEvents
)

size_label.setAlignment(
    Qt.AlignmentFlag.AlignCenter
)

size_label.setStyleSheet(
    """
    QLabel {
        background: rgba(0, 0, 0, 190);
        color: white;
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 14px;
    }
    """
)

size_label.hide()


# ============================================================
# Save size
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
# Restore default window size
# ============================================================

def restore_default_size():

    print(
        "Restoring default window size: "
        f"{DEFAULT_WIDTH}x{DEFAULT_HEIGHT}"
    )

    if resize_overlay.active:
        resize_overlay.finish_resize()

    window.resize(
        DEFAULT_WIDTH,
        DEFAULT_HEIGHT,
    )

    save_window_size()

    resize_overlay.update_geometry()

    if window.isVisible():
        window.raise_()
        resize_overlay.raise_()

    print(
        "Window size restored: "
        f"{window.width()}x{window.height()}"
    )


# ============================================================
# Resize overlay
# ============================================================

class ResizeOverlay(QWidget):

    def __init__(self):

        super().__init__(window)

        self.setMouseTracking(True)

        self.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground,
            True,
        )

        self.setStyleSheet(
            "background: transparent;"
        )

        self.active = False
        self.resize_edges = set()

        # Mouse position at resize start.
        self.start_mouse = QPoint()

        # Window size at resize start.
        self.start_width = 0
        self.start_height = 0

        # These are the only values used to calculate
        # resize deltas.
        #
        # We deliberately DO NOT use screen geometry.
        #
        # LayerShell owns the actual window position.
        self.start_window_x = 0
        self.start_window_y = 0

        self.last_width = 0
        self.last_height = 0

        self.resize_timer = QTimer(self)

        self.resize_timer.setInterval(8)

        self.resize_timer.timeout.connect(
            self.poll_resize
        )

    # --------------------------------------------------------
    # Resize mask
    # --------------------------------------------------------

    def update_mask(self):

        width = max(
            1,
            self.width(),
        )

        height = max(
            1,
            self.height(),
        )

        border = RESIZE_BORDER

        region = QRegion()

        # Left edge.
        region = region.united(
            QRegion(
                0,
                0,
                min(border, width),
                height,
            )
        )

        # Bottom edge.
        region = region.united(
            QRegion(
                0,
                max(
                    0,
                    height - border,
                ),
                width,
                min(
                    border,
                    height,
                ),
            )
        )

        self.setMask(region)

    # --------------------------------------------------------
    # Keep overlay on window.
    # --------------------------------------------------------

    def update_geometry(self):

        self.setGeometry(
            window.rect()
        )

        self.update_mask()

        self.raise_()

    # --------------------------------------------------------
    # Determine resize edges.
    # --------------------------------------------------------

    def edges_at(self, position):

        edges = set()

        if position.x() <= RESIZE_BORDER:

            edges.add("left")

        if position.y() >= (
            self.height() - RESIZE_BORDER
        ):

            edges.add("bottom")

        return edges

    # --------------------------------------------------------
    # Cursor shape.
    # --------------------------------------------------------

    def update_cursor(self, edges):

        if (
            "left" in edges
            and "bottom" in edges
        ):

            self.setCursor(
                Qt.CursorShape.SizeBDiagCursor
            )

        elif "left" in edges:

            self.setCursor(
                Qt.CursorShape.SizeHorCursor
            )

        elif "bottom" in edges:

            self.setCursor(
                Qt.CursorShape.SizeVerCursor
            )

        else:

            self.unsetCursor()

    # --------------------------------------------------------
    # Start resize.
    # --------------------------------------------------------

    def begin_resize(self, edges):

        if not edges:
            return

        global_mouse = QCursor.pos()

        self.active = True

        self.resize_edges = set(edges)

        self.start_mouse = QPoint(
            global_mouse
        )

        self.start_width = window.width()

        self.start_height = window.height()

        # ----------------------------------------------------
        # IMPORTANT
        #
        # Capture the actual window position at resize start.
        #
        # Do NOT use screen_geometry.right().
        #
        # The LayerShell surface is already anchored to the
        # top-right. We only need mouse DELTAS from this point.
        # ----------------------------------------------------

        global_window_position = (
            window.mapToGlobal(
                QPoint(0, 0)
            )
        )

        self.start_window_x = (
            global_window_position.x()
        )

        self.start_window_y = (
            global_window_position.y()
        )

        self.last_width = (
            self.start_width
        )

        self.last_height = (
            self.start_height
        )

        print(
            "Resize started: "
            f"size="
            f"{self.start_width}x"
            f"{self.start_height} "
            f"edges={edges} "
            f"mouse="
            f"{global_mouse.x()},"
            f"{global_mouse.y()} "
            f"window="
            f"{self.start_window_x},"
            f"{self.start_window_y}"
        )

        self.show_size()

        self.resize_timer.start()

    # --------------------------------------------------------
    # Poll global cursor and resize.
    # --------------------------------------------------------

    def poll_resize(self):

        if not self.active:
            return

        global_mouse = QCursor.pos()

        new_width = (
            self.start_width
        )

        new_height = (
            self.start_height
        )

        # ----------------------------------------------------
        # LEFT EDGE
        #
        # Moving the mouse LEFT makes the window wider.
        #
        # Moving the mouse RIGHT makes the window narrower.
        #
        # We calculate ONLY the movement since resize started.
        #
        # This is independent of the monitor's virtual-desktop
        # coordinates.
        # ----------------------------------------------------

        if "left" in self.resize_edges:

            delta_x = (
                global_mouse.x()
                - self.start_mouse.x()
            )

            new_width = (
                self.start_width
                - delta_x
            )

            new_width = max(
                MIN_WIDTH,
                new_width,
            )

        # ----------------------------------------------------
        # BOTTOM EDGE
        #
        # Moving down makes the window taller.
        # Moving up makes it shorter.
        # ----------------------------------------------------

        if "bottom" in self.resize_edges:

            delta_y = (
                global_mouse.y()
                - self.start_mouse.y()
            )

            new_height = (
                self.start_height
                + delta_y
            )

            new_height = max(
                MIN_HEIGHT,
                new_height,
            )

        # ----------------------------------------------------
        # Prevent useless resize calls.
        # ----------------------------------------------------

        if (
            new_width == self.last_width
            and new_height == self.last_height
        ):

            return

        self.last_width = new_width

        self.last_height = new_height

        window.resize(
            new_width,
            new_height,
        )

        self.update_geometry()

        self.show_size()

        print(
            "Resize update: "
            f"mouse="
            f"{global_mouse.x()},"
            f"{global_mouse.y()} "
            f"size="
            f"{new_width}x"
            f"{new_height}"
        )

    # --------------------------------------------------------
    # Finish resize.
    # --------------------------------------------------------

    def finish_resize(self):

        if not self.active:
            return

        global_mouse = QCursor.pos()

        self.resize_timer.stop()

        self.active = False

        self.resize_edges.clear()

        save_window_size()

        print(
            "Resize finished: "
            f"size="
            f"{window.width()}x"
            f"{window.height()} "
            f"mouse="
            f"{global_mouse.x()},"
            f"{global_mouse.y()}"
        )

        self.unsetCursor()

        self.hide_size()

    # --------------------------------------------------------
    # Size indicator.
    # --------------------------------------------------------

    def show_size(self):

        size_label.setText(
            f"{window.width()} × "
            f"{window.height()}"
        )

        size_label.adjustSize()

        cursor = QCursor.pos()

        size_label.move(
            cursor.x()
            - size_label.width() // 2,
            cursor.y()
            - size_label.height()
            - 20,
        )

        size_label.show()

        size_label.raise_()

    def hide_size(self):

        size_label.hide()

    # --------------------------------------------------------
    # Mouse press.
    # --------------------------------------------------------

    def mousePressEvent(self, event):

        if (
            event.button()
            != Qt.MouseButton.LeftButton
        ):

            event.ignore()
            return

        edges = self.edges_at(
            event.position().toPoint()
        )

        if edges:

            self.begin_resize(edges)

            event.accept()

            return

        event.ignore()

    # --------------------------------------------------------
    # Mouse move.
    # --------------------------------------------------------

    def mouseMoveEvent(self, event):

        if self.active:

            event.accept()

            return

        edges = self.edges_at(
            event.position().toPoint()
        )

        self.update_cursor(edges)

        event.accept()

    # --------------------------------------------------------
    # Mouse release.
    # --------------------------------------------------------

    def mouseReleaseEvent(self, event):

        if (
            event.button()
            == Qt.MouseButton.LeftButton
        ):

            self.finish_resize()

            event.accept()

            return

        event.ignore()

    # --------------------------------------------------------
    # Overlay resize.
    # --------------------------------------------------------

    def resizeEvent(self, event):

        self.update_mask()

        super().resizeEvent(event)


resize_overlay = ResizeOverlay()

resize_overlay.setGeometry(
    window.rect()
)

resize_overlay.update_mask()


# ============================================================
# Window event watcher
# ============================================================

class WindowResizeWatcher(QObject):

    def eventFilter(self, obj, event):

        if event.type() == QEvent.Type.Resize:

            resize_overlay.update_geometry()

            if resize_overlay.active:

                resize_overlay.show_size()

        return False


resize_watcher = WindowResizeWatcher(
    app
)

window.installEventFilter(
    resize_watcher
)


# ============================================================
# Show / hide
# ============================================================

def show_window():

    print(
        "Showing HASS Companion"
    )

    window.show()

    resize_overlay.show()

    resize_overlay.update_geometry()

    window.raise_()

    resize_overlay.raise_()

    window.activateWindow()

    print(
        "Window geometry after show: "
        f"{window.geometry().getRect()}"
    )


def hide_window():

    save_window_size()

    if resize_overlay.active:

        resize_overlay.finish_resize()

    resize_overlay.hide()

    window.hide()


def toggle_window():

    if window.isVisible():

        hide_window()

    else:

        show_window()


# ============================================================
# ESC
# ============================================================

escape_shortcut = QShortcut(
    QKeySequence(
        Qt.Key.Key_Escape
    ),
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
    menu,
)

restore_action = QAction(
    "Restore Default Size",
    menu,
)

quit_action = QAction(
    "Quit",
    menu,
)

menu.addAction(
    open_action
)

menu.addSeparator()

menu.addAction(
    restore_action
)

menu.addSeparator()

menu.addAction(
    quit_action
)

tray.setContextMenu(
    menu
)

# ============================================================
# Tray activation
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

restore_action.triggered.connect(
    restore_default_size
)

quit_action.triggered.connect(
    app.quit
)


# ============================================================
# Shutdown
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