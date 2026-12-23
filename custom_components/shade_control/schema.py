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
    ACTION_FOLLOW_EXTENSION,
    ACTION_OPEN,
    ACTION_POSITION,
    ACTION_TILT,
    AWNING_ACTIONS,
    BLIND_ACTIONS,
    BLIND_CONDITION_PAIRS,
    BLIND_CONDITIONS,
    CONF_AWNING_ACTION,
    CONF_AWNING_POSITION,
    CONF_COMMAND_GAP,
    CONF_HOT_HYSTERESIS,
    CONF_HOT_SENSOR,
    CONF_HOT_THRESHOLD,
    CONF_KIND,
    CONF_LIFT_CHANGE,
    CONF_LIFT_INTERVAL,
    CONF_LIFT_MODE,
    CONF_MIN_ANGLE,
    CONF_OCCUPANCY_SENSORS,
    CONF_OPEN_DELAY,
    CONF_OVERRIDE_ENABLED,
    CONF_OVERRIDE_END,
    CONF_OVERRIDE_MIN_MOVE,
    CONF_OVERRIDE_MIN_TILT,
    CONF_OVERRIDE_MINUTES,
    CONF_OVERRIDE_TIME,
    CONF_POSITION_GLASS_BOTTOM,
    CONF_POSITION_GLASS_TOP,
    CONF_RAIN_HOLD,
    CONF_RAIN_SENSORS,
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
    MODES,
    RULE_AFTER,
    RULE_BLIND_CONDITIONS,
    RULE_BLIND_DELAYS,
    RULE_CONDITIONS,
    RULE_ID,
    RULE_KEEP,
    RULE_KEEP_UNTIL_RAISED,
    RULE_KEEP_WHILE,
    RULE_MODES,
    RULE_NAME,
    RULE_TARGET,
    RULE_TARGETS,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    STRATEGIES,
    STRATEGY_CONDITIONS,
    TILT_BLOCK_SUN,
    TILT_FIXED,
)
from .rules import upgrade_rule

PERCENT = vol.All(vol.Coerce(int), vol.Range(0, 100))
MINUTES = vol.All(vol.Coerce(float), vol.Range(0, 24 * 60))

# Controller settings that are not overridable per blind
CONTROLLER_ONLY_DEFAULTS: dict[str, Any] = {
    CONF_SEASON_THRESHOLD: 16.0,  # degrees C
    CONF_SEASON_HYSTERESIS: 1.0,  # K
    CONF_HOT_THRESHOLD: 20.0,  # degrees C
    CONF_HOT_HYSTERESIS: 1.0,  # K
    CONF_WIND_HOLD: 10,  # minutes
    CONF_RAIN_HOLD: 30,  # minutes: fabric takes longer to dry than wind to calm
    CONF_COMMAND_GAP: 2.0,  # seconds
}

# Controller defaults a blind can override
SHADE_ACTION_DEFAULTS: dict[str, Any] = {
    CONF_SHADE_ACTION: ACTION_CLOSE,  # works on any cover (older entries: favourite)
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
    # A manual move must cover one of these to start an override
    CONF_OVERRIDE_MIN_MOVE: 15,  # position %
    CONF_OVERRIDE_MIN_TILT: 50,  # tilt %
}
# Tilt that blocks the sun, lift that follows the open limit: everything but
# the sensors (those are per blind)
BLOCK_SUN_DEFAULTS: dict[str, Any] = {
    CONF_SLAT_WIDTH: 68.0,  # mm
    CONF_SLAT_SPACING: 59.0,  # mm
    # [angle deg from horizontal, tilt %]
    CONF_TILT_CALIBRATION: [[-2, 100], [15, 75], [31, 50], [54, 25], [90, 0]],
    CONF_TILT_MARGIN: 5.0,  # degrees
    CONF_MIN_ANGLE: -90,  # degrees; -90 = no minimum, 0 = at most horizontal
    CONF_RETILT_CHANGE: 5,  # %
    CONF_RETILT_INTERVAL: 10,  # minutes
}
OPEN_LIMIT_DEFAULTS: dict[str, Any] = {
    CONF_POSITION_GLASS_TOP: 100,  # 100 and 0: the travel matches the glass
    CONF_POSITION_GLASS_BOTTOM: 0,
    CONF_LIFT_CHANGE: 5,  # %
    CONF_LIFT_INTERVAL: 10,  # minutes
}
OVERRIDABLE_DEFAULTS: dict[str, Any] = {
    **SHADE_ACTION_DEFAULTS,
    **BLOCK_SUN_DEFAULTS,
    **OPEN_LIMIT_DEFAULTS,
    **DELAY_DEFAULTS,
    **OVERRIDE_DEFAULTS,
}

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


def validate_blind_conditions(value: Any) -> list[str]:
    """Blind conditions: known ones, never both forms of a fact."""
    value = vol.Schema([vol.In(BLIND_CONDITIONS)])(value or [])
    for on, off in BLIND_CONDITION_PAIRS:
        if on in value and off in value:
            raise vol.Invalid(f"{on} and {off} together never apply")
    return value


RULE_SCHEMA = vol.All(
    upgrade_rule,
    vol.Schema(
        {
            vol.Required(RULE_ID): cv.string,
            vol.Optional(RULE_NAME, default=""): cv.string,
            vol.Optional(RULE_BLIND_DELAYS): cv.boolean,
            vol.Optional(
                RULE_BLIND_CONDITIONS, default=list
            ): validate_blind_conditions,
            vol.Optional(RULE_MODES, default=list): [vol.In(MODES)],
            vol.Optional(RULE_CONDITIONS, default=list): _conditions,
            vol.Optional(RULE_TARGET, default="hold"): vol.In(RULE_TARGETS),
            vol.Optional("shade_action"): SHADE_ACTION_SCHEMA,
            vol.Optional(RULE_WAIT): MINUTES,
            vol.Optional(RULE_WAIT_WHILE): _conditions,
            vol.Optional(RULE_KEEP): MINUTES,
            vol.Optional(RULE_KEEP_WHILE): _conditions,
            vol.Optional(RULE_KEEP_UNTIL_RAISED): cv.boolean,
            vol.Optional(RULE_AFTER): vol.Any(None, cv.string),
        }
    ),
)
RULES_SCHEMA = vol.All(cv.ensure_list, [RULE_SCHEMA])


def _no_strategy_conditions(value: list[str]) -> list[str]:
    if found := [c for c in value if c in STRATEGY_CONDITIONS]:
        raise vol.Invalid(f"a strategy row can't depend on the strategy: {found}")
    return value


# Auto, the awning strategy: rows like the rule list's, the target a strategy
STRATEGY_ROW_SCHEMA = vol.Schema(
    {
        vol.Optional(RULE_ID): cv.string,
        vol.Optional(RULE_NAME, default=""): cv.string,
        vol.Optional(RULE_BLIND_CONDITIONS, default=list): vol.All(
            validate_blind_conditions, _no_strategy_conditions
        ),
        vol.Optional(RULE_CONDITIONS, default=list): _conditions,
        vol.Required(RULE_TARGET): vol.In(STRATEGIES),
    }
)
STRATEGY_ROWS_SCHEMA = vol.All(cv.ensure_list, [STRATEGY_ROW_SCHEMA])


def controller_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The controller's settings with defaults filled in."""
    return {
        CONF_SEASON_SENSOR: None,
        CONF_HOT_SENSOR: None,
        CONF_WIND_SENSORS: [],
        CONF_RAIN_SENSORS: [],
        CONF_OCCUPANCY_SENSORS: [],  # the house's: someone home
        CONF_RULES: None,  # never edited: the default list
        **CONTROLLER_ONLY_DEFAULTS,
        **OVERRIDABLE_DEFAULTS,
        **{k: v for k, v in options.items() if v is not None},
    }


def blind_settings(
    controller: Mapping[str, Any], blind: Mapping[str, Any]
) -> dict[str, Any]:
    """A blind's settings: its own where it has them, else the controller's
    defaults."""
    merged = dict(blind)
    for key, default in OVERRIDABLE_DEFAULTS.items():
        value = blind.get(key)
        if value is None:
            value = controller.get(key)
        merged[key] = default if value is None else value
    # A blind's own occupancy sensors (its room's) replace the controller's
    merged[CONF_OCCUPANCY_SENSORS] = list(
        blind.get(CONF_OCCUPANCY_SENSORS)
        or controller.get(CONF_OCCUPANCY_SENSORS)
        or []
    )
    merged.setdefault(CONF_KIND, KIND_BLIND)
    return merged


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
        follows = (
            self.lift_mode == LIFT_OPEN_LIMIT or self.action == ACTION_FOLLOW_EXTENSION
        )
        return (
            self.action,
            None if follows else self.position,
            None if self.tilt_mode == TILT_BLOCK_SUN else self.tilt,
            self.tilt_mode,
            self.lift_mode,
        )


def shade_action(
    settings: Mapping[str, Any], override: Mapping[str, Any] | None = None
) -> ShadeAction:
    """The shade action of a blind, or a rule's own (override). A rule's
    own action lifts and tilts as it says: fixed unless it sets the lift or
    tilt mode, never the blind's open limit or block the sun."""
    values = {**settings, **(override or {})}
    if override:
        for key in (CONF_TILT_MODE, CONF_LIFT_MODE):
            values[key] = override.get(key) or (
                TILT_FIXED if key == CONF_TILT_MODE else LIFT_FIXED
            )
    if values.get(CONF_KIND) == KIND_AWNING:
        action = values.get(CONF_AWNING_ACTION, ACTION_OPEN)
        return ShadeAction(action, position=int(values.get(CONF_AWNING_POSITION, 50)))
    action = values.get(CONF_SHADE_ACTION, ACTION_CLOSE)
    if action not in (ACTION_FAVOURITE, ACTION_CLOSE, ACTION_POSITION, ACTION_TILT):
        action = ACTION_CLOSE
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
