"""The dashboard: serve its strategy and cards, and load them in the frontend.

The dashboard itself is generated in the browser, by
frontend/shade-control-strategy.js, which loads the shared part and the
cards from the same folder. Users don't need to add them as dashboard
resources, also not for the cards on their own dashboards.

*Edit rules* on the cards: a card can't open Home Assistant's flow
dialogs, so it marks the controller (or a blind) here, opens the
integration's page and presses the button there. The next options flow
of the controller (or reconfigure flow of that blind) within
EDIT_RULES_TIME then starts at its rules, once.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import time
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

FILENAME = "shade-control-strategy.js"
FRONTEND_PATH = Path(__file__).parent / "frontend"
FRONTEND_URL = f"/{DOMAIN}"
STRATEGY_URL = f"{FRONTEND_URL}/{FILENAME}"
# Flows marked to start at the rules: entry or subentry ID → until (monotonic)
EDIT_RULES = f"{DOMAIN}_edit_rules"
# How long a mark holds (seconds): time to open the integration's page and
# press Configure (or Reconfigure)
EDIT_RULES_TIME = 120


async def async_register_strategy(hass: HomeAssistant) -> None:
    """Serve the frontend folder, and load the strategy with the frontend."""
    websocket_api.async_register_command(hass, ws_edit_rules)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(FRONTEND_PATH), cache_headers=False)]
    )
    # Without the frontend (as in a headless setup) there's nothing to load it
    if "frontend" in hass.config.components:
        # The files' hash makes browsers fetch them again after an update,
        # also when it doesn't change the manifest's version (an install
        # from a commit); the strategy passes it on to the files it loads
        version = await hass.async_add_executor_job(_files_hash)
        add_extra_js_url(hass, f"{STRATEGY_URL}?v={version}")


def _files_hash() -> str:
    """A short hash of the frontend files' contents."""
    digest = hashlib.sha256()
    for path in sorted(FRONTEND_PATH.glob("*.js")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/edit_rules",
        vol.Required("entity_id"): str,
        vol.Optional("controller", default=False): bool,
    }
)
@callback
def ws_edit_rules(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Mark the rules of a blind (by one of its entities) or, with
    controller, of the controller: its next flow starts there."""
    entity = er.async_get(hass).async_get(msg["entity_id"])
    if entity is None or entity.platform != DOMAIN or not entity.config_entry_id:
        connection.send_error(msg["id"], "not_found", "Not a Shade Control entity")
        return
    entry_id = entity.config_entry_id
    subentry_id = None if msg["controller"] else entity.config_subentry_id
    hass.data.setdefault(EDIT_RULES, {})[subentry_id or entry_id] = (
        time.monotonic() + EDIT_RULES_TIME
    )
    connection.send_result(
        msg["id"], {"entry_id": entry_id, "subentry_id": subentry_id}
    )


def take_edit_rules(hass: HomeAssistant, key: str) -> bool:
    """Whether the flow of this entry or subentry ID should start at the
    rules (the mark is used up)."""
    until = hass.data.get(EDIT_RULES, {}).pop(key, None)
    return until is not None and time.monotonic() < until
