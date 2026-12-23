"""The shade_control integration: turn modes, sensors and conditions into
reliable cover commands.

One controller entry (house-wide settings and the rule list, in its
options) with one subentry per blind or awning. The controller
(controller.py) runs the blinds (blind.py) and the send queue; it's kept in
entry.runtime_data. Changing the options or adding, editing or removing a
blind reloads the entry.

Before the blinds start, wrapper.py hides (or shows again) the original
covers as the blinds are set; a blind's cover follows renames of its
entity. Removing the integration shows every hidden original again.

The actions set_mode, resend and set_awning_strategy are platform entity
services on the blinds' mode selects and the awnings' strategy selects
(each ignores the other's), registered once in async_setup, as is the dashboard
(dashboard.py).
"""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.select import DOMAIN as SELECT_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, service
from homeassistant.helpers.entity_registry import (
    EVENT_ENTITY_REGISTRY_UPDATED,
    EventEntityRegistryUpdatedData,
)
from homeassistant.helpers.typing import ConfigType

from .const import (
    ACTION_FAVOURITE,
    ATTR_MODE,
    ATTR_SEND,
    ATTR_STRATEGY,
    CONF_SHADE_ACTION,
    DOMAIN,
    MODES,
    SERVICE_RESEND,
    SERVICE_SET_AWNING_STRATEGY,
    SERVICE_SET_MODE,
    STRATEGY_CHOICES,
)
from .controller import ShadeController
from .dashboard import async_register_strategy
from .entity import create_devices
from .wrapper import apply_hiding, follow_rename, restore_all

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.COVER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ShadeControlConfigEntry = ConfigEntry[ShadeController]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions and the dashboard."""
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_MODE,
        entity_domain=SELECT_DOMAIN,
        schema={
            vol.Required(ATTR_MODE): vol.In(MODES),
            vol.Optional(ATTR_SEND, default=True): cv.boolean,
        },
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
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_AWNING_STRATEGY,
        entity_domain=SELECT_DOMAIN,
        schema={vol.Required(ATTR_STRATEGY): vol.In(STRATEGY_CHOICES)},
        func="async_set_awning_strategy_service",
    )
    await async_register_strategy(hass)
    return True


async def async_migrate_entry(
    hass: HomeAssistant, entry: ShadeControlConfigEntry
) -> bool:
    """Bring an older config entry up to date.

    1.2: the shade action's default became close. A controller that never
    chose one keeps the old default, the favourite position, so nothing
    changes for an existing installation."""
    if entry.version > 1:
        return False  # from a newer version: can't go back
    if entry.minor_version < 2:
        options = dict(entry.options)
        if options.get(CONF_SHADE_ACTION) is None:
            options[CONF_SHADE_ACTION] = ACTION_FAVOURITE
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: ShadeControlConfigEntry
) -> bool:
    """Start the controller and set up its entities."""
    # Before the update listener: this may change the blinds' cover setting
    apply_hiding(hass, entry)
    controller = ShadeController(hass, entry)
    await controller.async_start()
    entry.runtime_data = controller
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    @callback
    def _renamed(data: EventEntityRegistryUpdatedData) -> bool:
        return data["action"] == "update" and "old_entity_id" in data

    @callback
    def _on_renamed(event: Event[EventEntityRegistryUpdatedData]) -> None:
        data = event.data
        follow_rename(hass, entry, data["old_entity_id"], data["entity_id"])  # type: ignore[typeddict-item]

    entry.async_on_unload(
        hass.bus.async_listen(
            EVENT_ENTITY_REGISTRY_UPDATED, _on_renamed, event_filter=_renamed
        )
    )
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


async def async_remove_entry(
    hass: HomeAssistant, entry: ShadeControlConfigEntry
) -> None:
    """Show the hidden original covers again, with their own IDs."""
    restore_all(hass, entry)
