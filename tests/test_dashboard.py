"""Tests for serving the dashboard's strategy and cards."""

from http import HTTPStatus
from unittest.mock import patch

from custom_components.shade_control.const import DOMAIN
from custom_components.shade_control.dashboard import (
    FRONTEND_URL,
    STRATEGY_URL,
    _files_hash,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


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
    assert "ll-strategy-dashboard-shade-control" in strategy
    # It loads the others with its own version
    assert "shade-control-common.js${VERSION}" in strategy
    assert "shade-control-blind-card.js${VERSION}" in strategy
    assert "custom:shade-control-blind-card" in strategy
    # sun_exposure's dashboard: its windows (for the facades) and its pages
    assert "ll-strategy-dashboard-sun-exposure" in common
    assert "windowEntities" in common
    assert "sun.generate(config.sun" in strategy
    # The card is defined and offered in the card picker
    assert 'const CARD = "shade-control-blind-card"' in card
    assert "window.customCards" in card


async def test_loads_the_strategy_with_the_files_hash(hass: HomeAssistant) -> None:
    """The frontend loads the strategy with a hash of the files as version."""
    with patch("custom_components.shade_control.dashboard.add_extra_js_url") as add_url:
        hass.config.components.add("frontend")
        assert await async_setup_component(hass, DOMAIN, {})
    add_url.assert_called_once_with(hass, f"{STRATEGY_URL}?v={_files_hash()}")
    assert len(_files_hash()) == 12
