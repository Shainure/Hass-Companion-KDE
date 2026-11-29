"""User settings and shortcut bindings, stored outside the repo.

The file holds the Home Assistant token, so it is written with
mode 600 and never lives in the project directory.

Shape:
    {
      "ha_url": "https://...",
      "token": "long-lived access token",
      "shortcuts": {
        "script.some_name": {"keys": "Meta+Alt+F12", "name": "Friendly"}
      }
    }
"""

import json
import os
from pathlib import Path


CONFIG_DIR = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    / "hass-companion"
)

CONFIG_PATH = CONFIG_DIR / "config.json"


def default_config():

    return {
        "ha_url": "",  # set on first run; see url_dialog.py
        "token": "",
        "shortcuts": {},
    }


def load():

    if not CONFIG_PATH.exists():
        return default_config()

    data = json.loads(CONFIG_PATH.read_text())

    config = default_config()
    config.update(data)

    return config


def save(config):

    CONFIG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    fd = os.open(
        CONFIG_PATH,
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
        0o600,
    )

    with os.fdopen(fd, "w") as handle:
        json.dump(config, handle, indent=2)

    # os.open keeps the mode only for new files.
    os.chmod(CONFIG_PATH, 0o600)
