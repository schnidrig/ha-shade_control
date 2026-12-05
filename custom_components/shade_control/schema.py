"""Defaults, schemas and merging of the controller's and a blind's settings.

The controller entry's options hold the house-wide settings and the rule
list. A blind (subentry) stores only what differs from the controller's
defaults (shade action, delays, manual override), the same way sun_exposure
stores thresholds: blind_settings() fills in the rest.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import voluptuous as vol

from homeassistant.helpers import config_validation as cv

from .const import (
    ACTION_CLOSE,
    ACTION_FAVOURITE,
    ACTION_OPEN,
    ACTION_POSITION,
    ACTION_TILT,
    AWNING_ACTIONS,
    BLIND_ACTIONS,
    CONF_AWNING_ACTION,
    CONF_AWNING_POSITION,
    CONF_COMMAND_GAP,
    CONF_GROUP_COVERS,
    CONF_KIND,
    CONF_LIFT_CHANGE,
    CONF_LIFT_INTERVAL,
    CONF_LIFT_MODE,
    CONF_OPEN_DELAY,
    CONF_OVERRIDE_ENABLED,
    CONF_OVERRIDE_END,
    CONF_OVERRIDE_MINUTES,
    CONF_OVERRIDE_TIME,
    CONF_RAISE_DELAY,
    CONF_RETILT_CHANGE,
    CONF_RETILT_INTERVAL,
    CONF_RULES,
    CONF_SEASON_HYSTERESIS,
    CONF_SEASON_SENSOR,
    CONF_SEASON_THRESHOLD,
    CONF_SHADE_ACTION,
    CONF_SHADE_DELAY,
    CONF_SHADE_POSITION,
    CONF_SHADE_TILT,
    CONF_SLAT_SPACING,
    CONF_SLAT_WIDTH,
    CONF_TILT_CALIBRATION,
    CONF_TILT_MARGIN,
    CONF_TILT_MODE,
    CONF_TRAVEL_TIME,
    CONF_WIND_HOLD,
    CONF_WIND_SENSORS,
    END_MINUTES,
    END_TARGET_CHANGE,
    END_TIME,
    KIND_AWNING,
    KIND_BLIND,
    LIFT_FIXED,
    LIFT_OPEN_LIMIT,
    RULE_AFTER,
    RULE_BUILTIN,
    RULE_CONDITIONS,
    RULE_ID,
    RULE_KEEP,
    RULE_KEEP_WHILE,
    RULE_NAME,
    RULE_SHORTCUTS,
    RULE_TARGET,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    SHORTCUTS,
    TARGET_MODE,
    TARGETS,
    TILT_BLOCK_SUN,
    TILT_FIXED,
)

PERCENT = vol.All(vol.Coerce(int), vol.Range(0, 100))
MINUTES = vol.All(vol.Coerce(float), vol.Range(0, 24 * 60))

# Controller settings that are not overridable per blind
CONTROLLER_ONLY_DEFAULTS: dict[str, Any] = {
    CONF_SEASON_THRESHOLD: 16.0,  # degrees C
    CONF_SEASON_HYSTERESIS: 1.0,  # K
    CONF_WIND_HOLD: 10,  # minutes
    CONF_COMMAND_GAP: 2.0,  # seconds
}

# Controller defaults a blind can override
SHADE_ACTION_DEFAULTS: dict[str, Any] = {
    CONF_SHADE_ACTION: ACTION_FAVOURITE,
    CONF_SHADE_POSITION: 0,  # lift %, 0 = fully down
    CONF_SHADE_TILT: 50,  # tilt %
    CONF_TILT_MODE: TILT_FIXED,
    CONF_LIFT_MODE: LIFT_FIXED,
    CONF_AWNING_ACTION: ACTION_OPEN,
    CONF_AWNING_POSITION: 50,
}
DELAY_DEFAULTS: dict[str, Any] = {
    CONF_SHADE_DELAY: 0,  # minutes
    CONF_OPEN_DELAY: 15,  # minutes
}
OVERRIDE_DEFAULTS: dict[str, Any] = {
    CONF_OVERRIDE_ENABLED: True,
    CONF_OVERRIDE_END: END_TARGET_CHANGE,
    CONF_OVERRIDE_MINUTES: 60,
    CONF_OVERRIDE_TIME: "07:00:00",
    CONF_TRAVEL_TIME: 120,  # seconds a cover may take after our command
}
OVERRIDABLE_DEFAULTS: dict[str, Any] = {
    **SHADE_ACTION_DEFAULTS,
    **DELAY_DEFAULTS,
    **OVERRIDE_DEFAULTS,
}

# Per-blind only: block the sun, follow the open limit
BLOCK_SUN_DEFAULTS: dict[str, Any] = {
    CONF_SLAT_WIDTH: 80.0,  # mm
    CONF_SLAT_SPACING: 70.0,  # mm
    CONF_TILT_CALIBRATION: [[0, 100], [75, 0]],  # [angle deg, tilt %]
    CONF_TILT_MARGIN: 5.0,  # degrees
    CONF_RETILT_CHANGE: 5,  # %
    CONF_RETILT_INTERVAL: 10,  # minutes
}
OPEN_LIMIT_DEFAULTS: dict[str, Any] = {
    CONF_RAISE_DELAY: 10,  # minutes
    CONF_LIFT_CHANGE: 5,  # %
    CONF_LIFT_INTERVAL: 10,  # minutes
}
BLIND_ONLY_DEFAULTS: dict[str, Any] = {**BLOCK_SUN_DEFAULTS, **OPEN_LIMIT_DEFAULTS}

SHADE_ACTION_FIELDS: dict[vol.Marker, Any] = {
    vol.Optional(CONF_SHADE_ACTION): vol.In(BLIND_ACTIONS),
    vol.Optional(CONF_SHADE_POSITION): PERCENT,
    vol.Optional(CONF_SHADE_TILT): PERCENT,
    vol.Optional(CONF_TILT_MODE): vol.In([TILT_FIXED, TILT_BLOCK_SUN]),
    vol.Optional(CONF_LIFT_MODE): vol.In([LIFT_FIXED, LIFT_OPEN_LIMIT]),
    vol.Optional(CONF_AWNING_ACTION): vol.In(AWNING_ACTIONS),
    vol.Optional(CONF_AWNING_POSITION): PERCENT,
}
SHADE_ACTION_SCHEMA = vol.Schema(SHADE_ACTION_FIELDS)


def _conditions(value: Any) -> list[Any]:
    """Conditions as a list (syntax only; blind.py validates them fully)."""
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        value = [value]
    return cv.CONDITIONS_SCHEMA(value)


RULE_SCHEMA = vol.Schema(
    {
        vol.Required(RULE_ID): cv.string,
        vol.Optional(RULE_NAME, default=""): cv.string,
        vol.Optional(RULE_BUILTIN): cv.string,
        vol.Optional(RULE_SHORTCUTS, default=list): [vol.In(SHORTCUTS)],
        vol.Optional(RULE_CONDITIONS, default=list): _conditions,
        vol.Optional(RULE_TARGET, default="hold"): vol.In([*TARGETS, TARGET_MODE]),
        vol.Optional("shade_action"): SHADE_ACTION_SCHEMA,
        vol.Optional(RULE_WAIT): MINUTES,
        vol.Optional(RULE_WAIT_WHILE): _conditions,
        vol.Optional(RULE_KEEP): MINUTES,
        vol.Optional(RULE_KEEP_WHILE): _conditions,
        vol.Optional(RULE_AFTER): vol.Any(None, cv.string),
    }
)
RULES_SCHEMA = vol.All(cv.ensure_list, [RULE_SCHEMA])


def controller_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The controller's settings with defaults filled in."""
    return {
        CONF_SEASON_SENSOR: None,
        CONF_WIND_SENSORS: [],
        CONF_GROUP_COVERS: [],
        CONF_RULES: [],
        **CONTROLLER_ONLY_DEFAULTS,
        **OVERRIDABLE_DEFAULTS,
        **{k: v for k, v in options.items() if v is not None},
    }


def blind_settings(
    controller: Mapping[str, Any], blind: Mapping[str, Any]
) -> dict[str, Any]:
    """A blind's settings: its own where it has them, else the controller's
    defaults (or the per-blind defaults)."""
    merged = dict(blind)
    for key in OVERRIDABLE_DEFAULTS:
        merged[key] = blind.get(key, controller.get(key, OVERRIDABLE_DEFAULTS[key]))
    for key, default in BLIND_ONLY_DEFAULTS.items():
        merged.setdefault(key, default)
    merged.setdefault(CONF_KIND, KIND_BLIND)
    return merged


def only_differences(
    values: Mapping[str, Any], controller: Mapping[str, Any]
) -> dict[str, Any]:
    """The overridable values that differ from the controller's (to store)."""
    result = {}
    for key, default in OVERRIDABLE_DEFAULTS.items():
        value = values.get(key)
        if value is not None and value != controller.get(key, default):
            result[key] = value
    for key, default in BLIND_ONLY_DEFAULTS.items():
        if key in values and values[key] is not None and values[key] != default:
            result[key] = values[key]
    return result


@dataclass(frozen=True)
class ShadeAction:
    """How a cover shades.

    action: favourite / close / position / tilt (blinds), open / favourite /
    position
    (awnings). position: lift %, tilt: tilt % (fixed variants).
    """

    action: str
    position: int = 0
    tilt: int = 50
    tilt_mode: str = TILT_FIXED
    lift_mode: str = LIFT_FIXED

    @property
    def key(self) -> tuple[Any, ...]:
        """For the dedup: the computed tilt or lift of the sun-following
        variants isn't part of it (those update on their own)."""
        return (
            self.action,
            None if self.lift_mode == LIFT_OPEN_LIMIT else self.position,
            None if self.tilt_mode == TILT_BLOCK_SUN else self.tilt,
            self.tilt_mode,
            self.lift_mode,
        )


def shade_action(
    settings: Mapping[str, Any], override: Mapping[str, Any] | None = None
) -> ShadeAction:
    """The shade action of a blind, or a rule's own (override)."""
    values = {**settings, **(override or {})}
    if values.get(CONF_KIND) == KIND_AWNING:
        action = values.get(CONF_AWNING_ACTION, ACTION_OPEN)
        return ShadeAction(action, position=int(values.get(CONF_AWNING_POSITION, 50)))
    action = values.get(CONF_SHADE_ACTION, ACTION_FAVOURITE)
    if action not in (ACTION_FAVOURITE, ACTION_CLOSE, ACTION_POSITION, ACTION_TILT):
        action = ACTION_FAVOURITE
    return ShadeAction(
        action,
        position=int(values.get(CONF_SHADE_POSITION, 0)),
        tilt=int(values.get(CONF_SHADE_TILT, 50)),
        tilt_mode=values.get(CONF_TILT_MODE, TILT_FIXED)
        if action == ACTION_TILT
        else TILT_FIXED,
        lift_mode=values.get(CONF_LIFT_MODE, LIFT_FIXED)
        if action in (ACTION_POSITION, ACTION_TILT)
        else LIFT_FIXED,
    )


def override_end_choices() -> list[str]:
    """When a manual override ends."""
    return [END_TARGET_CHANGE, END_MINUTES, END_TIME]
