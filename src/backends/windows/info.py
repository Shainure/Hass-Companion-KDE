"""Facts and start-up hooks that differ on Windows."""

NAME = "windows"

# The taskbar's edge and thickness come from each screen's work area.
DETECTS_TASKBAR = True

# Capping the page's memory was measured to save a lot here.
DEFAULT_LIMIT_BROWSER_MEMORY = True

# Python only trusts the root certificates stored locally; Windows fetches
# others on demand, so HTTPS checks go through Windows' own store.
USES_TRUSTSTORE = True


def configure_app(app):
    """Called once per process, right after QApplication exists."""


def on_tray_start(exec_path, icon_path):
    """Called by the tray process on start. Nothing to keep up to date."""
