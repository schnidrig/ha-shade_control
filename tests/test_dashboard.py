"""Tests for serving the dashboard's strategy."""

from http import HTTPStatus

from custom_components.shade_control.const import DOMAIN
from custom_components.shade_control.dashboard import STRATEGY_URL
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_serves_the_dashboard_strategy(hass: HomeAssistant, hass_client) -> None:
    """The integration serves the strategy's JavaScript."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    response = await client.get(STRATEGY_URL)
    assert response.status == HTTPStatus.OK
    assert "javascript" in response.content_type
    text = await response.text()
    assert "ll-strategy-dashboard-shade-control" in text
    # sun_exposure's dashboard: its windows (for the facades) and its pages
    assert "ll-strategy-dashboard-sun-exposure" in text
    assert "windowEntities" in text
    assert "sun.generate(config.sun" in text
