"""Binary sensors: each blind's override, the controller's shading season,
hot season, and wind and rain protection."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import END_TARGET_CHANGE
from .controller import RAIN, WIND, ShadeController, is_binary
from .engine import Protection, ProtectionState, ShadingSeason
from .entity import BlindEntity, ControllerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """The controller's sensors and one override sensor per blind."""
    controller = entry.runtime_data
    async_add_entities(
        [
            ShadingSeasonSensor(controller),
            HotSeasonSensor(controller),
            ProtectionSensor(controller, WIND),
            ProtectionSensor(controller, RAIN),
        ]
    )
    for blind in controller.blinds.values():
        async_add_entities([OverrideSensor(blind)], config_subentry_id=blind.id)


class OverrideSensor(BlindEntity, BinarySensorEntity):
    """On while the blind's manual override is on."""

    def __init__(self, blind) -> None:
        """The blind's override."""
        super().__init__(blind, "binary_sensor", "override")

    @property
    def is_on(self) -> bool:
        """Whether the manual override is on."""
        return self.blind.override.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Since when, until when, and who moved the cover; the last move
        by hand (whether or not it started the override)."""
        override = self.blind.override
        attributes: dict[str, Any] = {}
        if override.active:
            attributes = {
                "since": override.since,
                "until": override.until
                if override.end_mode != END_TARGET_CHANGE
                else "target_change",
                "cause": override.cause,
            }
            if override.move:
                attributes["move"] = override.move
        if self.blind.moves.last:
            attributes["last_move"] = self.blind.moves.last
        return attributes


def _season_attributes(season: ShadingSeason, sensor: str | None) -> dict[str, Any]:
    """Whether the season is set by hand and what it would be otherwise,
    and the input behind it: its sensor and, for a numeric one, the
    threshold and hysteresis."""
    attributes = {
        "overridden": season.override is not None,
        "automatic": STATE_ON if season.automatic else STATE_OFF,
        "sensor": sensor or None,
    }
    if not sensor or is_binary(sensor):
        return attributes
    return {
        **attributes,
        "threshold": season.threshold,
        "hysteresis": season.hysteresis,
    }


class ShadingSeasonSensor(ControllerEntity, BinarySensorEntity):
    """The shading season: on while sun shading may run."""

    def __init__(self, controller: ShadeController) -> None:
        """The controller's shading season."""
        super().__init__(controller, "binary_sensor", "shading_season")

    @property
    def is_on(self) -> bool:
        """Whether it is shading season."""
        return self.controller.season.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The input behind it."""
        return _season_attributes(self.controller.season, self.controller.season_sensor)


class HotSeasonSensor(ControllerEntity, BinarySensorEntity):
    """The hot season: on in heat (for rows such as the default heat row)."""

    def __init__(self, controller: ShadeController) -> None:
        """The controller's hot season."""
        super().__init__(controller, "binary_sensor", "hot_season")

    @property
    def is_on(self) -> bool:
        """Whether it is hot season."""
        return self.controller.hot.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The input behind it."""
        return _season_attributes(self.controller.hot, self.controller.hot_sensor)


# The state attribute while a sensor is on (wind's as before rain existed)
ACTIVE_STATE = {WIND: "windy", RAIN: "raining"}


class ProtectionSensor(ControllerEntity, BinarySensorEntity):
    """On while wind or rain protection is active, including the hold time.

    No device class: it says what the controller does, it isn't an alarm
    (the safety class means "on = unsafe", and Home Assistant lists those
    among the security entities).
    """

    def __init__(self, controller: ShadeController, key: str) -> None:
        """The controller's wind or rain protection."""
        super().__init__(controller, "binary_sensor", f"{key}_protection")
        self._key = key

    @property
    def _protection(self) -> Protection:
        return self.controller.wind if self._key == WIND else self.controller.rain

    @property
    def is_on(self) -> bool:
        """Whether covers are protected."""
        return self._protection.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The state machine's state, the end of the hold time and the
        sensors behind it."""
        state = self._protection.state
        sensors = (
            self.controller.wind_sensors
            if self._key == WIND
            else self.controller.rain_sensors
        )
        return {
            "state": ACTIVE_STATE[self._key]
            if state == ProtectionState.ACTIVE
            else str(state),
            "until": self._protection.until,
            "sensors": sensors,
        }
