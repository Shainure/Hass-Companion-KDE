import sys
from pathlib import Path

import app_log

app_log.install()

from PySide6.QtCore import (
    QEvent,
    QTimer,
    QObject,
    QPoint,
    QSettings,
    QStandardPaths,
    QUrl,
    Qt,
)

from PySide6.QtGui import (
    QGuiApplication,
    QIcon,
    QKeySequence,
    QRegion,
    QShortcut,
)

from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
)

from PySide6.QtWebEngineWidgets import (
    QWebEngineView,
)

import copy
import time
from concurrent.futures import ThreadPoolExecutor

import config
import ha_client
from kwin_hotkeys import KWinHotkeys
import app_log
import desktop_entry
import ha_icon
from layershell_bridge import configure_window
from settings_dialog import SettingsDialog
from tray_item import TrayItem
from url_dialog import UrlDialog


# ============================================================
# Configuration
# ============================================================

# Home Assistant URL, token and shortcuts are read from
# ~/.config/hass-companion/config.json (see src/config.py).
app_config = config.load()

DEFAULT_WIDTH = 900
DEFAULT_HEIGHT = 650

MIN_WIDTH = 400
MIN_HEIGHT = 300

# Screen used when no tray click has happened yet.
TARGET_SCREEN = "DP-2"

# Distance from the top edge of the screen to the panel and menu.
# The top bar is floating, so this must clear it. Tune for your bar.
PANEL_TOP_OFFSET = 56

# Gap from the screen edge for panel positions that are not under the bar.
EDGE_MARGIN = 20

# Width of the edge strips that start a resize.
RESIZE_BORDER = 24

MENU_WIDTH = 240

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

FALLBACK_ICON = ASSETS_DIR / "hass-companion.svg"


def current_icon_path():
    """The HA favicon for the configured instance, else the bundled icon."""

    return ha_icon.get(app_config["ha_url"]) or FALLBACK_ICON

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
app.setDesktopFileName("hass_companion.desktop")
app.setQuitOnLastWindowClosed(False)
app.setWindowIcon(QIcon(str(current_icon_path())))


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


# ============================================================
# Default screen
# ============================================================

default_screen = None

for screen in app.screens():

    if screen.name() == TARGET_SCREEN:
        default_screen = screen
        break

if default_screen is None:

    default_screen = app.primaryScreen()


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

window.resize(
    max(MIN_WIDTH, saved_width),
    max(MIN_HEIGHT, saved_height),
)


# ============================================================
# Load Home Assistant
# ============================================================

if app_config["ha_url"]:

    window.setUrl(
        QUrl(app_config["ha_url"])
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
# Panel placement
#
# panel_origin is the panel's top-left in global screen
# coordinates. It is tracked here because Wayland does not
# expose the global pointer position to the app.
# ============================================================

panel_screen = None
panel_origin = QPoint()


def panel_window_handle():
    """The panel's current QWindow.

    Do not cache it: setUrl() on a web view that is not shown yet
    deletes its native window, which leaves a cached handle dangling.
    """

    window.winId()

    return window.windowHandle()


def set_panel_origin(screen, global_x, global_y):
    """Move the panel so its top-left is at global (x, y)."""

    global panel_screen, panel_origin

    panel_screen = screen

    panel_origin = QPoint(
        global_x,
        global_y,
    )

    geometry = screen.geometry()

    # Layer-shell margins are relative to the screen's top-left.
    configure_window(
        panel_window_handle(),
        screen,
        left_margin=global_x - geometry.x(),
        top_margin=global_y - geometry.y(),
        on_demand_keyboard=True,
    )


def place_window(x, y):
    """Anchor the panel under the tray click at global (x, y)."""

    screen = QGuiApplication.screenAt(
        QPoint(x, y)
    ) or default_screen

    geometry = screen.geometry()

    left = (
        x
        - window.width() // 2
    )

    left = max(
        geometry.x(),
        min(
            left,
            geometry.right() - window.width(),
        ),
    )

    set_panel_origin(
        screen,
        left,
        geometry.y() + PANEL_TOP_OFFSET,
    )


def default_click_point():
    """Top-centre of the default screen, used without a tray click."""

    geometry = default_screen.geometry()

    return (
        geometry.center().x(),
        geometry.y(),
    )


def place_at_position(name):
    """Place the panel at one of the nine screen positions."""

    vertical, horizontal = ha_client.POSITION_CODES[name]

    geometry = default_screen.geometry()

    width = window.width()
    height = window.height()

    x = {
        "left": geometry.x() + EDGE_MARGIN,
        "center": geometry.x() + (geometry.width() - width) // 2,
        "right": geometry.x() + geometry.width() - width - EDGE_MARGIN,
    }[horizontal]

    y = {
        # Top row sits below the floating top bar.
        "top": geometry.y() + PANEL_TOP_OFFSET,
        "middle": geometry.y() + (geometry.height() - height) // 2,
        "bottom": geometry.y() + geometry.height() - height - EDGE_MARGIN,
    }[vertical]

    set_panel_origin(default_screen, x, y)


place_window(*default_click_point())


# ============================================================
# Resize overlay
# ============================================================

class ResizeOverlay(QWidget):
    """Transparent strips on the left, right and bottom edges.

    Pointer positions are converted to global coordinates with
    panel_origin, so the edge can move while it is being dragged.
    """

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
        self.edges = set()

        # Distance from the pointer to the grabbed edge, so the
        # edge does not jump when the drag starts.
        self.grab_left = 0
        self.grab_right = 0
        self.grab_bottom = 0

        self.start_left = 0
        self.start_right = 0

        self.size_label = QLabel(self)

        self.size_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.size_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.size_label.setStyleSheet(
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

        self.size_label.hide()

    # --------------------------------------------------------
    # Geometry
    # --------------------------------------------------------

    def update_geometry(self):

        self.setGeometry(
            window.rect()
        )

        self.update_mask()

        self.raise_()

    def update_mask(self):

        width = max(1, self.width())
        height = max(1, self.height())

        border = RESIZE_BORDER

        region = QRegion()

        region = region.united(
            QRegion(0, 0, min(border, width), height)
        )

        region = region.united(
            QRegion(
                max(0, width - border),
                0,
                min(border, width),
                height,
            )
        )

        region = region.united(
            QRegion(
                0,
                max(0, height - border),
                width,
                min(border, height),
            )
        )

        self.setMask(region)

    # --------------------------------------------------------
    # Edges and cursor
    # --------------------------------------------------------

    def edges_at(self, position):

        edges = set()

        if position.x() < RESIZE_BORDER:
            edges.add("left")

        if position.x() >= self.width() - RESIZE_BORDER:
            edges.add("right")

        if position.y() >= self.height() - RESIZE_BORDER:
            edges.add("bottom")

        return edges

    def update_cursor(self, edges):

        horizontal = bool(edges & {"left", "right"})
        vertical = "bottom" in edges

        if horizontal and vertical:

            if "left" in edges:
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            else:
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)

        elif horizontal:
            self.setCursor(Qt.CursorShape.SizeHorCursor)

        elif vertical:
            self.setCursor(Qt.CursorShape.SizeVerCursor)

        else:
            self.unsetCursor()

    # --------------------------------------------------------
    # Resize
    # --------------------------------------------------------

    def begin_resize(self, pos, edges):

        self.active = True
        self.edges = set(edges)

        self.start_left = panel_origin.x()
        self.start_right = panel_origin.x() + window.width()

        if "left" in edges:
            self.grab_left = pos.x()

        if "right" in edges:
            self.grab_right = window.width() - pos.x()

        if "bottom" in edges:
            self.grab_bottom = window.height() - pos.y()

        self.show_size()

    def continue_resize(self, pos):

        # Global pointer position from the panel origin.
        pointer_x = panel_origin.x() + pos.x()
        pointer_y = panel_origin.y() + pos.y()

        left = panel_origin.x()
        right = left + window.width()
        top = panel_origin.y()

        if "left" in self.edges:

            left = min(
                pointer_x - self.grab_left,
                self.start_right - MIN_WIDTH,
            )

            left = max(
                left,
                panel_screen.geometry().x(),
            )

            right = self.start_right

        if "right" in self.edges:

            right = max(
                pointer_x + self.grab_right,
                left + MIN_WIDTH,
            )

        height = window.height()

        if "bottom" in self.edges:

            height = max(
                pointer_y + self.grab_bottom - top,
                MIN_HEIGHT,
            )

        width = right - left

        if left != panel_origin.x():

            set_panel_origin(
                panel_screen,
                left,
                top,
            )

        window.resize(
            width,
            height,
        )

        self.update_geometry()

        self.show_size()

    def finish_resize(self):

        if not self.active:
            return

        self.active = False
        self.edges.clear()

        save_window_size()

        self.hide_size()

    # --------------------------------------------------------
    # Size label (drawn inside the window)
    # --------------------------------------------------------

    def show_size(self):

        self.size_label.setText(
            f"{window.width()} × {window.height()}"
        )

        self.size_label.adjustSize()

        self.size_label.move(
            self.width()
            - self.size_label.width()
            - 16,
            self.height()
            - self.size_label.height()
            - 16,
        )

        self.size_label.show()

        self.size_label.raise_()

    def hide_size(self):

        self.size_label.hide()

    # --------------------------------------------------------
    # Mouse events
    # --------------------------------------------------------

    def mousePressEvent(self, event):

        if event.button() != Qt.MouseButton.LeftButton:

            event.ignore()
            return

        pos = event.position().toPoint()

        edges = self.edges_at(pos)

        if edges:

            self.begin_resize(pos, edges)

            event.accept()
            return

        event.ignore()

    def mouseMoveEvent(self, event):

        pos = event.position().toPoint()

        if self.active:

            self.continue_resize(pos)

        else:

            self.update_cursor(
                self.edges_at(pos)
            )

        event.accept()

    def mouseReleaseEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:

            self.finish_resize()

            event.accept()
            return

        event.ignore()

    def resizeEvent(self, event):

        self.update_mask()

        super().resizeEvent(event)


resize_overlay = ResizeOverlay()

resize_overlay.update_geometry()


# ============================================================
# Window event watcher
# ============================================================

class WindowResizeWatcher(QObject):

    def eventFilter(self, obj, event):

        if event.type() == QEvent.Type.Resize:

            resize_overlay.update_geometry()

        elif event.type() == QEvent.Type.WindowDeactivate:

            # Focus moved elsewhere: a click outside the panel.
            behaviour = app_config["behaviour"]["close_on_outside"]

            if (
                window.isVisible()
                and behaviour.get(panel_opened_by, False)
            ):

                global last_outside_hide

                last_outside_hide = time.monotonic()

                hide_window()

        return False


resize_watcher = WindowResizeWatcher(
    app
)

window.installEventFilter(
    resize_watcher
)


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

    if resize_overlay.active:
        resize_overlay.finish_resize()

    window.resize(
        DEFAULT_WIDTH,
        DEFAULT_HEIGHT,
    )

    save_window_size()

    resize_overlay.update_geometry()


# ============================================================
# Show / hide
# ============================================================

last_click = None


url_dialog = None


def ask_url_then(callback):
    """First run: ask for the Home Assistant address, then continue.

    Non-blocking: exec() would stall the tray's D-Bus call while open.
    """

    global url_dialog

    url_dialog = UrlDialog(app_config["ha_url"])

    def accepted():

        new_config = copy.deepcopy(app_config)
        new_config["ha_url"] = url_dialog.url()

        save_app_config(new_config)

        callback()

    url_dialog.accepted.connect(accepted)

    url_dialog.show()
    url_dialog.raise_()
    url_dialog.activateWindow()


# Where the panel was last opened from: "tray" or "shortcut".
panel_opened_by = None

# Set when the panel was hidden by an outside click, so the tray click
# that caused it does not reopen the panel straight away.
last_outside_hide = 0.0

page_discarded = False

unload_timer = QTimer(app)
unload_timer.setSingleShot(True)
unload_timer.timeout.connect(lambda: unload_page())


def show_panel(source, click=None, position=None):

    global last_click, panel_opened_by

    if not app_config["ha_url"]:

        ask_url_then(lambda: show_panel(source, click, position))
        return

    panel_opened_by = source

    if click is not None:

        last_click = click
        place_window(*click)

    else:

        place_at_position(position)

    unload_timer.stop()

    resume_page()

    window.show()

    resize_overlay.update_geometry()

    resize_overlay.show()

    window.raise_()

    window.activateWindow()


def show_at(x, y):

    show_panel("tray", click=(x, y))


def hide_window():

    save_window_size()

    if resize_overlay.active:

        resize_overlay.finish_resize()

    resize_overlay.hide()

    window.hide()

    schedule_unload()


def toggle_at(x, y):

    tray_menu.hide()

    # The tray click may have been caused by an outside-click hide.
    if time.monotonic() - last_outside_hide < 0.6:

        return

    if window.isVisible():

        hide_window()

    else:

        show_at(x, y)


def toggle_position(position):

    if window.isVisible():

        hide_window()

    else:

        show_panel("shortcut", position=position)


def schedule_unload():
    """Discard the web page after a delay, if the option is on."""

    behaviour = app_config["behaviour"]

    if not behaviour["unload_when_hidden"]:
        return

    delay = max(0, int(behaviour["unload_delay"]))

    if delay == 0:

        unload_page()

    else:

        unload_timer.start(delay * 1000)


def unload_page():

    global page_discarded

    if window.isVisible():
        return

    page.setLifecycleState(
        QWebEnginePage.LifecycleState.Discarded
    )

    page_discarded = True


def resume_page():

    global page_discarded

    if page.lifecycleState() != QWebEnginePage.LifecycleState.Active:

        page.setLifecycleState(
            QWebEnginePage.LifecycleState.Active
        )

    if page_discarded:

        # A discarded page is not reliably redrawn, so load it again.
        window.reload()
        page_discarded = False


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
# Tray menu (layer-shell popup under the tray icon)
# ============================================================

class TrayMenu(QWidget):
    """Small layer-shell popup placed under the tray icon.

    A QMenu cannot be placed on Wayland (the compositor positions
    top-level popups), so this is a plain window placed like the panel.
    It hides when it loses focus or after an item is chosen.
    """

    def __init__(self, items):

        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint,
        )

        layout = QVBoxLayout(self)

        layout.setContentsMargins(6, 6, 6, 6)

        layout.setSpacing(2)

        for label, callback in items:

            button = QPushButton(label)

            button.setFlat(True)

            button.clicked.connect(
                lambda _checked=False, cb=callback: self.run(cb)
            )

            layout.addWidget(button)

        self.setFixedWidth(MENU_WIDTH)

        self.setStyleSheet(
            """
            TrayMenu {
                background: rgba(30, 30, 30, 240);
                border-radius: 8px;
            }
            QPushButton {
                color: white;
                text-align: left;
                padding: 6px 10px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 40);
            }
            """
        )

        # Creates the native QWindow so LayerShell can attach to it.
        self.winId()

    def run(self, callback):

        self.hide()

        callback()

    def event(self, event):

        if event.type() == QEvent.Type.WindowDeactivate:

            self.hide()

        return super().event(event)

    def keyPressEvent(self, event):

        if event.key() == Qt.Key.Key_Escape:

            self.hide()
            return

        super().keyPressEvent(event)


def show_tray_menu(x, y):

    if tray_menu.isVisible():

        tray_menu.hide()
        return

    screen = QGuiApplication.screenAt(
        QPoint(x, y)
    ) or default_screen

    geometry = screen.geometry()

    left = (
        x
        - tray_menu.width() // 2
    )

    left = max(
        geometry.x(),
        min(
            left,
            geometry.right() - tray_menu.width(),
        ),
    )

    configure_window(
        tray_menu.windowHandle(),
        screen,
        left_margin=left - geometry.x(),
        top_margin=geometry.y() + PANEL_TOP_OFFSET - geometry.y(),
        on_demand_keyboard=True,
    )

    tray_menu.show()

    tray_menu.activateWindow()


tray_menu = TrayMenu([
    (
        "Open Home Assistant",
        lambda: show_at(*(last_click or default_click_point())),
    ),
    (
        "Restore Default Size",
        restore_default_size,
    ),
    (
        "Shortcuts and settings…",
        lambda: open_settings(),
    ),
    (
        "Quit",
        app.quit,
    ),
])


# ============================================================
# System tray (StatusNotifierItem, receives click position)
# ============================================================

tray = TrayItem(
    "hass-companion",
    APP_NAME,
    str(current_icon_path()),
)

tray.activated.connect(
    toggle_at
)

tray.context_requested.connect(
    show_tray_menu
)


# ============================================================
# Home Assistant scripts and global shortcuts
# ============================================================

script_executor = ThreadPoolExecutor(max_workers=2)

hotkeys = KWinHotkeys(
    lambda action_id: run_binding(action_id)
)

def action_id_for(binding):
    """Stable KDE action name for one entity + action pair."""

    return f"{binding['entity']}__{binding['action']}"


def run_binding(action_id):

    entity_id, _sep, action = action_id.rpartition("__")

    if entity_id == ha_client.PANEL_DOMAIN:

        toggle_position(action.split(":", 1)[-1])
        return

    cfg = app_config

    if not cfg["token"]:

        print(
            f"Cannot run {entity_id}: no access token set",
            file=sys.stderr,
            flush=True,
        )
        return

    def work():

        try:

            ha_client.call_action(
                cfg["ha_url"],
                cfg["token"],
                entity_id,
                action,
            )

            print(
                f"Ran {action} on {entity_id}",
                flush=True,
            )

        except ha_client.HAError as exc:

            print(
                f"{action} on {entity_id} failed: {exc}",
                file=sys.stderr,
                flush=True,
            )

    script_executor.submit(work)


def apply_shortcuts():
    """Send every saved binding to the KWin script (replaces all)."""

    entries = []

    for binding in app_config["bindings"]:

        if not binding.get("keys") or not binding.get("enabled", True):
            continue

        domain = binding["entity"].split(".", 1)[0]

        try:
            label = ha_client.action_label(domain, binding["action"])
        except KeyError:
            label = binding["action"]

        entries.append((
            action_id_for(binding),
            f"{binding.get('name', binding['entity'])}: {label}",
            binding["keys"],
        ))

    try:
        hotkeys.apply(entries)
    except RuntimeError as exc:
        print(
            f"Could not apply shortcuts: {exc}",
            file=sys.stderr,
            flush=True,
        )


def save_app_config(new_config):

    global app_config

    old_url = app_config["ha_url"]

    app_config = new_config

    config.save(app_config)

    apply_shortcuts()

    # Apply the lazy-loading setting to the panel's current state.
    unload_timer.stop()

    if not window.isVisible():
        schedule_unload()

    if app_config["ha_url"] != old_url and app_config["ha_url"]:

        window.setUrl(
            QUrl(app_config["ha_url"])
        )

        # The tray icon is read at startup, so a new instance's
        # favicon shows after a restart.
        ha_icon.get(app_config["ha_url"])


settings_dialog = None


def open_settings():

    global settings_dialog

    if settings_dialog is not None and settings_dialog.isVisible():

        settings_dialog.raise_()
        settings_dialog.activateWindow()
        return

    settings_dialog = SettingsDialog(
        copy.deepcopy(app_config),
        save_app_config,
    )

    settings_dialog.show()
    settings_dialog.raise_()
    settings_dialog.activateWindow()


# ============================================================
# Shutdown
# ============================================================

app.aboutToQuit.connect(
    save_window_size
)


# ============================================================
# Start (hidden until the tray icon is clicked)
# ============================================================

desktop_entry.ensure(
    exec_path=str(Path(__file__).resolve().parent.parent / "hass-companion"),
    icon_path=str(current_icon_path()),
)

apply_shortcuts()

sys.exit(
    app.exec()
)
