"""The shade_control integration: turn modes, sensors and conditions into
reliable cover commands.

One controller entry (house-wide settings and the rule list, in its
options) with one subentry per blind or awning. The controller
(controller.py) runs the blinds (blind.py) and the send queue; it's kept in
entry.runtime_data. Changing the options or adding, editing or removing a
blind reloads the entry.

The actions set_mode and resend are platform entity services on the
blinds' mode selects, registered once in async_setup.
"""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.select import DOMAIN as SELECT_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, service
from homeassistant.helpers.typing import ConfigType

from .const import ATTR_MODE, DOMAIN, MODES, SERVICE_RESEND, SERVICE_SET_MODE
from .controller import ShadeController
from .entity import create_devices

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ShadeControlConfigEntry = ConfigEntry[ShadeController]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions."""
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_MODE,
        entity_domain=SELECT_DOMAIN,
        schema={vol.Required(ATTR_MODE): vol.In(MODES)},
        func="async_set_mode_service",
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_RESEND,
        entity_domain=SELECT_DOMAIN,
        schema=None,
        func="async_resend_service",
    )
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: ShadeControlConfigEntry
) -> bool:
    """Start the controller and set up its entities."""
    controller = ShadeController(hass, entry)
    await controller.async_start()
    entry.runtime_data = controller
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    create_devices(hass, entry, controller)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: ShadeControlConfigEntry) -> None:
    """Reload after the options or the blinds changed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: ShadeControlConfigEntry
) -> bool:
    """Stop the controller and remove its entities."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded
