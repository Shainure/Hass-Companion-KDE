"""Start HASS Companion when the user logs in (XDG autostart).

Writes or removes ~/.config/autostart/hass_companion.desktop. Lives
outside the repo; the Settings checkbox is the only switch.
"""

import os
from pathlib import Path


AUTOSTART_PATH = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    / "autostart"
    / "hass_companion.desktop"
)


def is_enabled():

    return AUTOSTART_PATH.exists()


def set_enabled(enabled, exec_path, icon_path):

    if not enabled:

        AUTOSTART_PATH.unlink(missing_ok=True)
        return

    AUTOSTART_PATH.parent.mkdir(parents=True, exist_ok=True)

    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=HASS Companion\n"
        "Comment=Home Assistant companion panel and shortcuts\n"
        f"Exec={exec_path}\n"
        f"Icon={icon_path}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-KDE-autostart-after=panel\n"
    )

    if not AUTOSTART_PATH.exists() or AUTOSTART_PATH.read_text() != content:
        AUTOSTART_PATH.write_text(content)
