"""User settings and shortcut bindings, stored outside the repo.

The file holds the Home Assistant token, so it is written with
a per-user folder and never lives in the project directory.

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
import secret_store


from appdirs import CONFIG_DIR

CONFIG_PATH = CONFIG_DIR / "config.json"


def default_config():

    return {
        "ha_url": "",  # set on first run; see url_dialog.py
        "token": "",
        "token_storage": "file",
        # Off: a redirect from Home Assistant is refused, because the access
        # token would be sent to wherever it points.
        "follow_redirects": False,
        "bindings": [],
        "behaviour": {
            "unload_when_hidden": False,
            "unload_delay": 5,
            "close_on_outside": {"tray": False, "shortcut": False},
            "resize_enabled": True,
            # Caps the web page's memory (see browser_flags.py).
            "limit_browser_memory": True,
            "browser_memory_mb": 512,
            "start_with_system": False,
            "debug_log": False,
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

        config = default_config()

        # A brand-new setup keeps the token in Credential Manager.
        if secret_store.available():
            config["token_storage"] = "credential_manager"

        return config

    data = _migrate(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))

    config = default_config()
    config.update(data)

    # A file copied from another system may name a store this one lacks.
    if config["token_storage"] not in ("credential_manager", "file"):
        config["token_storage"] = "credential_manager"

    if config["token_storage"] == "credential_manager":

        try:

            config["token"] = secret_store.get_token()

        except secret_store.SecretStoreError as exc:

            print(
                f"Token could not be read from Credential Manager: {exc}",
                flush=True,
            )
            config["token"] = ""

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
    """Write settings. The token goes to Credential Manager when that is selected.

    Raises secret_store.SecretStoreError if the token cannot be saved to
    Credential Manager, so the caller can show the error instead of losing it.
    """

    data = dict(config)

    if config.get("token_storage") == "credential_manager":

        secret_store.set_token(config.get("token", ""))

        data["token"] = ""

    elif secret_store.available():

        # Switched back to the file: remove the wallet copy.
        try:
            secret_store.delete_token()
        except secret_store.SecretStoreError:
            pass

    CONFIG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # %APPDATA% is private to the signed-in user, so the default
    # permissions are enough here.
    with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
