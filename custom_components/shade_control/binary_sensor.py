"""Binary sensors: each blind's override, the controller's heat gate and
wind protection."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import END_TARGET_CHANGE
from .controller import ShadeController
from .entity import BlindEntity, ControllerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """The controller's sensors and one override sensor per blind."""
    controller = entry.runtime_data
    async_add_entities([ShadingAllowed(controller), WindProtectionSensor(controller)])
    for blind in controller.blinds.values():
        async_add_entities([OverrideSensor(blind)], config_subentry_id=blind.id)


class OverrideSensor(BlindEntity, BinarySensorEntity):
    """On while a manual override pauses the blind."""

    def __init__(self, blind) -> None:
        """The blind's override."""
        super().__init__(blind, "binary_sensor", "override")

    @property
    def is_on(self) -> bool:
        """Whether the blind is paused."""
        return self.blind.override.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Since when, until when, and who moved the cover."""
        override = self.blind.override
        if not override.active:
            return {}
        return {
            "since": override.since,
            "until": override.until
            if override.end_mode != END_TARGET_CHANGE
            else "target changes",
            "cause": override.cause,
        }


class ShadingAllowed(ControllerEntity, BinarySensorEntity):
    """The heat gate: on while auto shading may run."""

    def __init__(self, controller: ShadeController) -> None:
        """The controller's heat gate."""
        super().__init__(controller, "binary_sensor", "shading_allowed")

    @property
    def is_on(self) -> bool:
        """Whether shading is allowed."""
        return self.controller.gate.allowed


class WindProtectionSensor(ControllerEntity, BinarySensorEntity):
    """On while wind protection is active, including the hold time.

    No device class: it says what the controller does, it isn't an alarm
    (the safety class means "on = unsafe", and Home Assistant lists those
    among the security entities).
    """

    def __init__(self, controller: ShadeController) -> None:
        """The controller's wind protection."""
        super().__init__(controller, "binary_sensor", "wind_protection")

    @property
    def is_on(self) -> bool:
        """Whether covers are protected."""
        return self.controller.wind.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The state machine's state and the end of the hold time."""
        return {
            "state": str(self.controller.wind.state),
            "until": self.controller.wind.until,
        }
