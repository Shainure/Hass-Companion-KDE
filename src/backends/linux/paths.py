"""Per-user folders on Linux (XDG)."""

import os
from pathlib import Path


CONFIG_DIR = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    / "hass-companion"
)

CACHE_DIR = (
    Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    / "hass-companion"
)
