"""Minimal Home Assistant REST client (stdlib only)."""

import json
import urllib.error
import urllib.request


TIMEOUT_SECONDS = 10


# Entity domain -> (service domain, service) used when its shortcut
# fires. Add a domain here to make its entities selectable.
ACTIONS = {
    "light": ("homeassistant", "toggle"),
    "switch": ("homeassistant", "toggle"),
    "input_boolean": ("homeassistant", "toggle"),
    "fan": ("homeassistant", "toggle"),
    "script": ("script", "turn_on"),
    "scene": ("scene", "turn_on"),
    "automation": ("automation", "trigger"),
    "button": ("button", "press"),
    "input_button": ("input_button", "press"),
    "climate": ("homeassistant", "toggle"),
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


def list_entities(base_url, token):
    """Return [(entity_id, friendly_name)] for entities that have an action."""

    states = _request(
        base_url,
        token,
        "GET",
        "/api/states",
    )

    entities = []

    for state in states:

        entity_id = state.get("entity_id", "")

        if domain_of(entity_id) not in ACTIONS:
            continue

        name = (
            state.get("attributes", {}).get("friendly_name")
            or entity_id
        )

        entities.append((entity_id, name))

    return sorted(entities, key=lambda item: item[1].lower())


def call_entity(base_url, token, entity_id):
    """Run the action for an entity, chosen by its domain."""

    domain = domain_of(entity_id)

    if domain not in ACTIONS:

        raise HAError(
            f"no action defined for {domain}"
        )

    service_domain, service = ACTIONS[domain]

    _request(
        base_url,
        token,
        "POST",
        f"/api/services/{service_domain}/{service}",
        {"entity_id": entity_id},
    )
