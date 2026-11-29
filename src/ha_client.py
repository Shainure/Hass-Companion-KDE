"""Minimal Home Assistant REST client (stdlib only)."""

import json
import urllib.error
import urllib.request


TIMEOUT_SECONDS = 10


# Category (entity domain) -> label shown in Settings.
CATEGORIES = {
    "light": "Lights",
    "switch": "Switches",
    "input_boolean": "Input booleans",
    "fan": "Fans",
    "climate": "Climate",
    "script": "Scripts",
    "scene": "Scenes",
    "automation": "Automations",
    "button": "Buttons",
    "input_button": "Input buttons",
}


# Category -> {action key: (service domain, service, label)}.
# The first action of a category is the default for new bindings.
ON_OFF_ACTIONS = {
    "toggle": ("homeassistant", "toggle", "Toggle"),
    "turn_on": ("homeassistant", "turn_on", "Turn on"),
    "turn_off": ("homeassistant", "turn_off", "Turn off"),
}

ACTIONS = {
    "light": ON_OFF_ACTIONS,
    "switch": ON_OFF_ACTIONS,
    "input_boolean": ON_OFF_ACTIONS,
    "fan": ON_OFF_ACTIONS,
    "climate": ON_OFF_ACTIONS,
    "script": {
        "run": ("script", "turn_on", "Run"),
    },
    "scene": {
        "activate": ("scene", "turn_on", "Activate"),
    },
    "automation": {
        "trigger": ("automation", "trigger", "Trigger"),
        "toggle": ("automation", "toggle", "Toggle"),
        "turn_on": ("automation", "turn_on", "Turn on"),
        "turn_off": ("automation", "turn_off", "Turn off"),
    },
    "button": {
        "press": ("button", "press", "Press"),
    },
    "input_button": {
        "press": ("input_button", "press", "Press"),
    },
}


# Pseudo-domain for the "show or hide the panel" shortcut.
PANEL_DOMAIN = "panel"

# position name -> (vertical, horizontal)
POSITION_CODES = {
    "top-left": ("top", "left"),
    "top-center": ("top", "center"),
    "top-right": ("top", "right"),
    "middle-left": ("middle", "left"),
    "center": ("middle", "center"),
    "middle-right": ("middle", "right"),
    "bottom-left": ("bottom", "left"),
    "bottom-center": ("bottom", "center"),
    "bottom-right": ("bottom", "right"),
}

POSITION_LABELS = {
    "top-left": "top left",
    "top-center": "top centre",
    "top-right": "top right",
    "middle-left": "middle left",
    "center": "centre",
    "middle-right": "middle right",
    "bottom-left": "bottom left",
    "bottom-center": "bottom centre",
    "bottom-right": "bottom right",
}


class HAError(Exception):
    pass


def _request(base_url, token, method, path, body=None):

    data = None

    if body is not None:
        data = json.dumps(body).encode()

    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=TIMEOUT_SECONDS,
        ) as response:

            return json.loads(response.read() or b"null")

    except urllib.error.HTTPError as exc:

        raise HAError(
            f"HTTP {exc.code} from {path}"
        ) from exc

    except urllib.error.URLError as exc:

        raise HAError(
            f"cannot reach Home Assistant: {exc.reason}"
        ) from exc


def domain_of(entity_id):

    return entity_id.split(".", 1)[0]


def action_label(domain, action):

    if domain == PANEL_DOMAIN:

        position = action.split(":", 1)[-1]

        return f"Show or hide at {POSITION_LABELS[position]}"

    return ACTIONS[domain][action][2]


def default_action(domain):

    return next(iter(ACTIONS[domain]))


def list_entities(base_url, token):
    """Return [{"entity_id", "name", "domain"}] for supported entities."""

    states = _request(
        base_url,
        token,
        "GET",
        "/api/states",
    )

    entities = []

    for state in states:

        entity_id = state.get("entity_id", "")
        domain = domain_of(entity_id)

        if domain not in CATEGORIES:
            continue

        entities.append({
            "entity_id": entity_id,
            "name": (
                state.get("attributes", {}).get("friendly_name")
                or entity_id
            ),
            "domain": domain,
        })

    return sorted(entities, key=lambda item: item["name"].lower())


def call_action(base_url, token, entity_id, action):
    """Run one action on one entity."""

    domain = domain_of(entity_id)

    if action not in ACTIONS.get(domain, {}):

        raise HAError(
            f"{action} is not available for {domain}"
        )

    service_domain, service, _label = ACTIONS[domain][action]

    _request(
        base_url,
        token,
        "POST",
        f"/api/services/{service_domain}/{service}",
        {"entity_id": entity_id},
    )


def check_connection(base_url, token):
    """Check the URL, then the token. Returns (ok, message).

    Step 1 sends no token: any HTTP answer means the server is reachable.
    Step 2 sends the token to /api/, which answers 200 when it is valid.
    """

    from urllib.parse import urlparse

    parsed = urlparse(base_url)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:

        return False, "The URL must start with http:// or https://"

    url = base_url.rstrip("/") + "/api/"

    try:

        urllib.request.urlopen(
            urllib.request.Request(url),
            timeout=TIMEOUT_SECONDS,
        ).close()

    except urllib.error.HTTPError:

        # Any HTTP status (401 included) means the server answered.
        pass

    except (urllib.error.URLError, OSError, ValueError) as exc:

        reason = getattr(exc, "reason", exc)

        return False, f"Cannot reach the URL: {reason}"

    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}"},
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=TIMEOUT_SECONDS,
        ) as response:

            body = json.loads(response.read() or b"{}")

    except urllib.error.HTTPError as exc:

        if exc.code in (401, 403):

            return False, "The server is reachable, but the token was rejected."

        return False, f"Unexpected answer from the server: HTTP {exc.code}"

    except (urllib.error.URLError, OSError, ValueError) as exc:

        return False, f"Token check failed: {exc}"

    message = body.get("message", "API running.")

    return True, f"Connected: {message}"
