"""Per-user folders on Windows.

Settings go in %APPDATA% (roaming), caches and logs in %LOCALAPPDATA%.
Both are private to the signed-in user by default.
"""

import os
from pathlib import Path


def _folder(variable, fallback):

    value = os.environ.get(variable)

    return Path(value) if value else Path.home() / fallback


CONFIG_BASE = _folder("APPDATA", "AppData/Roaming")

CACHE_BASE = _folder("LOCALAPPDATA", "AppData/Local")

CONFIG_DIR = CONFIG_BASE / "hass-companion"

CACHE_DIR = CACHE_BASE / "hass-companion"
