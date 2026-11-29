"""Writes the .desktop file that KDE needs to deliver global shortcuts.

Lives in ~/.local/share/applications, outside the repo. The file name
is the application's menu entry (the app ID).
"""

import os
from pathlib import Path

COMPONENT_NAME = "hass_companion.desktop"


DESKTOP_DIR = (
    Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    / "applications"
)

DESKTOP_PATH = DESKTOP_DIR / COMPONENT_NAME


def ensure(exec_path, icon_path):

    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=HASS Companion\n"
        "Comment=Home Assistant companion panel and shortcuts\n"
        f"Exec={exec_path}\n"
        f"Icon={icon_path}\n"
        "Terminal=false\n"
        "StartupNotify=false\n"
        "Categories=Network;Utility;\n"
    )

    if DESKTOP_PATH.exists() and DESKTOP_PATH.read_text() == content:
        return

    DESKTOP_DIR.mkdir(parents=True, exist_ok=True)

    DESKTOP_PATH.write_text(content)
