"""Devices and base entities.

The controller is one device; each blind is a device linked to it
(via_device), with the cover's area copied when it's created, so that
area and floor targets reach the blind's mode select.

Entity IDs are set explicitly from the cover's object id
(cover.living_room -> select.living_room_mode). Otherwise Home Assistant puts the
device's area in front of the name (select.living_room_living_room_mode).
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .blind import Blind
from .const import DOMAIN
from .controller import ShadeController

CONTROLLER_NAME = "Shade control"
CONTROLLER_OBJECT_ID = "shade_control"


# The devices as device registry arguments: a plain dict, since unpacking a
# DeviceInfo is deprecated (it became a dataclass in Home Assistant 2026.12)
def controller_device(entry: ConfigEntry) -> dict[str, Any]:
    """The controller's device."""
    return {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": CONTROLLER_NAME,
        "entry_type": DeviceEntryType.SERVICE,
        "model": "Controller",
    }


def blind_device(blind: Blind) -> dict[str, Any]:
    """A blind's device (linked to the controller's when it's created)."""
    return {
        "identifiers": {(DOMAIN, blind.id)},
        "name": blind.name,
        "entry_type": DeviceEntryType.SERVICE,
        "model": "Awning" if blind.kind == "awning" else "Blind",
    }


def cover_area(hass: HomeAssistant, cover: str) -> str | None:
    """The area of a cover: its entity's own, else its device's."""
    entry = er.async_get(hass).async_get(cover)
    if entry is None:
        return None
    if entry.area_id:
        return entry.area_id
    if entry.device_id and (device := dr.async_get(hass).async_get(entry.device_id)):
        return device.area_id
    return None


def create_devices(
    hass: HomeAssistant, entry: ConfigEntry, controller: ShadeController
) -> None:
    """Create the controller's and the blinds' devices; a new blind device
    gets the cover's area."""
    registry = dr.async_get(hass)
    controller.device_id = registry.async_get_or_create(
        config_entry_id=entry.entry_id, **controller_device(entry)
    ).id
    for blind in controller.blinds.values():
        device = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            config_subentry_id=blind.id,
            via_device_id=controller.device_id,
            **blind_device(blind),
        )
        if device.area_id is None and (area := cover_area(hass, blind.cover)):
            registry.async_update_device(device.id, area_id=area)


class BlindEntity(Entity):
    """An entity of one blind."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, blind: Blind, domain: str, key: str) -> None:
        """Name it by its function; the device's name goes in front."""
        self.blind = blind
        self._attr_unique_id = f"{blind.id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, blind.id)})
        self.entity_id = f"{domain}.{blind.object_id}_{key}"

    async def async_added_to_hass(self) -> None:
        """Follow the blind's state."""
        self.async_on_remove(self.blind.add_listener(self.async_write_ha_state))


class ControllerEntity(Entity):
    """An entity of the controller."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, controller: ShadeController, domain: str, key: str) -> None:
        """Name it by its function."""
        self.controller = controller
        entry = controller.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self.entity_id = f"{domain}.{CONTROLLER_OBJECT_ID}_{key}"

    async def async_added_to_hass(self) -> None:
        """Follow the controller's state."""
        self.async_on_remove(self.controller.add_listener(self.async_write_ha_state))
