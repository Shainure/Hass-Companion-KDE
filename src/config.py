"""User settings and shortcut bindings, stored outside the repo.

The file holds the Home Assistant token, so it is written with
mode 600 and never lives in the project directory.

Shape:
    {
      "ha_url": "https://...",
      "token": "long-lived access token",
      "bindings": [
        {"entity": "light.kitchen", "action": "toggle",
         "keys": "Meta+Alt+F9", "name": "Kitchen"}
      ]
    }
"""

import json
import os
from pathlib import Path

import ha_client


CONFIG_DIR = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    / "hass-companion"
)

CONFIG_PATH = CONFIG_DIR / "config.json"


def default_config():

    return {
        "ha_url": "",  # set on first run; see url_dialog.py
        "token": "",
        "bindings": [],
        "behaviour": {
            "unload_when_hidden": False,
            "unload_delay": 5,
            "close_on_outside": {"tray": False, "shortcut": False},
        },
    }


def _migrate(data):
    """Convert the older {"shortcuts": {entity: {keys, name}}} format."""

    if "shortcuts" not in data:
        return data

    bindings = data.get("bindings", [])

    for entity_id, info in data.pop("shortcuts").items():

        if not info.get("keys"):
            continue

        domain = entity_id.split(".", 1)[0]

        if domain not in ha_client.ACTIONS:
            continue

        bindings.append({
            "entity": entity_id,
            "action": ha_client.default_action(domain),
            "keys": info["keys"],
            "name": info.get("name", entity_id),
        })

    data["bindings"] = bindings

    return data


def load():

    if not CONFIG_PATH.exists():
        return default_config()

    data = _migrate(json.loads(CONFIG_PATH.read_text()))

    config = default_config()
    config.update(data)

    # Merge nested behaviour settings so newer keys get their defaults.
    defaults = default_config()["behaviour"]
    saved = data.get("behaviour", {})

    behaviour = dict(defaults)
    behaviour.update({k: v for k, v in saved.items() if k != "close_on_outside"})
    behaviour["close_on_outside"] = {
        **defaults["close_on_outside"],
        **saved.get("close_on_outside", {}),
    }

    config["behaviour"] = behaviour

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
