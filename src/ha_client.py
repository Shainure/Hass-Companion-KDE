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
