"""Tests for serving the dashboard's strategy and cards."""

from http import HTTPStatus
from unittest.mock import patch

from custom_components.shade_control.const import DOMAIN
from custom_components.shade_control.dashboard import (
    EDIT_RULES,
    FRONTEND_URL,
    STRATEGY_URL,
    _files_hash,
)
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from .conftest import add_cover, blind


async def _get(client, url: str) -> str:
    response = await client.get(url)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.content_type
    return await response.text()


async def test_serves_the_dashboard_strategy(hass: HomeAssistant, hass_client) -> None:
    """The integration serves the strategy, the shared part and the cards."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    strategy = await _get(client, STRATEGY_URL)
    common = await _get(client, f"{FRONTEND_URL}/shade-control-common.js")
    card = await _get(client, f"{FRONTEND_URL}/shade-control-blind-card.js")
    groups = await _get(client, f"{FRONTEND_URL}/shade-control-groups-card.js")
    status = await _get(client, f"{FRONTEND_URL}/shade-control-status-card.js")
    why = await _get(client, f"{FRONTEND_URL}/shade-control-why-card.js")
    timeline = await _get(client, f"{FRONTEND_URL}/shade-control-timeline-card.js")
    log = await _get(client, f"{FRONTEND_URL}/shade-control-log-card.js")
    inputs = await _get(client, f"{FRONTEND_URL}/shade-control-inputs-card.js")
    sensors = await _get(client, f"{FRONTEND_URL}/shade-control-sensors-card.js")
    assert "ll-strategy-dashboard-shade-control" in strategy
    # It loads the others with its own version
    assert "shade-control-common.js${VERSION}" in strategy
    assert "shade-control-${card}-card.js${VERSION}" in strategy
    for card_type in (
        "blind",
        "groups",
        "status",
        "why",
        "timeline",
        "log",
        "inputs",
        "sensors",
    ):
        assert f"custom:shade-control-{card_type}-card" in strategy
    # sun_exposure's dashboard: its windows (for the facades) and its pages
    assert "ll-strategy-dashboard-sun-exposure" in common
    assert "windowEntities" in common
    assert "sun.generate({ ...(config.sun ?? {}), awnings: false }" in strategy
    # The cards are defined and offered in the card picker
    for text, card_type in (
        (card, "blind"),
        (groups, "groups"),
        (status, "status"),
        (why, "why"),
        (timeline, "timeline"),
        (log, "log"),
        (inputs, "inputs"),
        (sensors, "sensors"),
    ):
        assert f'const CARD = "shade-control-{card_type}-card"' in text
        assert "window.customCards" in text


async def test_loads_the_strategy_with_the_files_hash(hass: HomeAssistant) -> None:
    """The frontend loads the strategy with a hash of the files as version."""
    with patch("custom_components.shade_control.dashboard.add_extra_js_url") as add_url:
        hass.config.components.add("frontend")
        assert await async_setup_component(hass, DOMAIN, {})
    add_url.assert_called_once_with(hass, f"{STRATEGY_URL}?v={_files_hash()}")
    assert len(_files_hash()) == 12


def _target(hass: HomeAssistant, entry, subentry_id: str) -> str:
    """The target sensor of a blind."""
    return next(
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if e.config_subentry_id == subentry_id and e.domain == "sensor"
    )


async def _reconfigure(hass: HomeAssistant, entry, subentry_id: str):
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, "blind"),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": subentry_id},
    )


async def test_edit_rules_starts_the_flows_at_the_rules(
    hass: HomeAssistant, hass_ws_client, covers, setup
) -> None:
    """A card's Edit rules: the next options flow (controller) or
    reconfigure flow (blind) starts at the rules, once; saving from there
    keeps everything else as stored."""
    add_cover(hass, "cover.b")
    stored = blind(
        "cover.b",
        sun_sensor="binary_sensor.sun",
        open_delay=5,
        shade_action="position",
        shade_position=30,
        rules_removed=["master_off"],
    )
    entry = await setup({}, [stored])
    subentry_id = next(iter(entry.subentries))
    target = _target(hass, entry, subentry_id)
    client = await hass_ws_client(hass)

    # The controller's rules (any of its entities, or a blind's)
    await client.send_json_auto_id(
        {"type": f"{DOMAIN}/edit_rules", "entity_id": target, "controller": True}
    )
    msg = await client.receive_json()
    assert msg["result"] == {"entry_id": entry.entry_id, "subentry_id": None}
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] is FlowResultType.MENU and r["step_id"] == "rules"
    await hass.config_entries.options.async_configure(
        r["flow_id"], {"next_step_id": "init"}
    )
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["step_id"] == "init"  # once

    # The blind's rules: save at once, nothing changes
    await client.send_json_auto_id(
        {"type": f"{DOMAIN}/edit_rules", "entity_id": target}
    )
    msg = await client.receive_json()
    assert msg["result"] == {"entry_id": entry.entry_id, "subentry_id": subentry_id}
    before = dict(entry.subentries[subentry_id].data)
    r = await _reconfigure(hass, entry, subentry_id)
    assert r["type"] is FlowResultType.MENU and r["step_id"] == "rules"
    assert "Left out: Master switch off" in r["description_placeholders"]["rules"]
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "save"}
    )
    assert r["type"] is FlowResultType.ABORT
    assert r["reason"] == "reconfigure_successful"
    # As a save through all the steps: only the default of ignore_season added
    assert dict(entry.subentries[subentry_id].data) == {
        "ignore_season": False,
        **before,
    }
    r = await _reconfigure(hass, entry, subentry_id)
    assert r["step_id"] == "reconfigure"  # once

    # A mark that ran out, and an entity that isn't Shade Control's
    hass.data[EDIT_RULES][subentry_id] = 0
    r = await _reconfigure(hass, entry, subentry_id)
    assert r["step_id"] == "reconfigure"
    hass.states.async_set("input_boolean.other", "on")
    await client.send_json_auto_id(
        {"type": f"{DOMAIN}/edit_rules", "entity_id": "input_boolean.other"}
    )
    msg = await client.receive_json()
    assert msg["error"]["code"] == "not_found"
