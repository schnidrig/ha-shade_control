"""Config, options and subentry flows.

- Config flow: the controller (single entry), with an optional bulk add of
  blinds: pick covers, see what was matched for each, create them all.
- Options flow: a menu. Settings, shade action, manual override, the rule
  list (add, add from a recipe, edit, move, delete, edit as YAML) and
  "Add blinds". Edits collect in the flow until "Save".
- Blind subentry flow: add or edit one blind. Overrides of the controller's
  defaults are stored only where they differ.

Suggestions come from the entity and device registries, never from entity
ids (they may have been renamed): sun_exposure's window entities whose
name or area matches the cover's, else binary sensors on a device with the
cover's name.
"""

from __future__ import annotations

from collections.abc import Mapping
import copy
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.components.cover import CoverDeviceClass, CoverEntityFeature
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_SUPPORTED_FEATURES
from homeassistant.core import HomeAssistant, callback, split_entity_id
from homeassistant.data_entry_flow import section
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    condition,
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    selector,
    translation,
)
from homeassistant.util import dt as dt_util

from .const import (
    ACTION_CLOSE,
    ACTION_FAVOURITE,
    ACTION_OPEN,
    ACTION_POSITION,
    ACTION_TILT,
    AWNING_ACTIONS,
    BLIND_ACTIONS,
    BLIND_CONDITIONS,
    CONF_AWNING_ACTION,
    CONF_AWNING_POSITION,
    CONF_COMMAND_GAP,
    CONF_COVER,
    CONF_DRY_AFTER_RAIN,
    CONF_EXTENSION_SENSOR,
    CONF_EXTRA_WIND_SENSORS,
    CONF_FURTHEST_OUT,
    CONF_HIDE_ORIGINAL,
    CONF_HIGHEST_POSITION,
    CONF_HIGHEST_PROTECT,
    CONF_HIGHEST_WHILE,
    CONF_HOT_HYSTERESIS,
    CONF_HOT_SENSOR,
    CONF_HOT_THRESHOLD,
    CONF_IGNORE_AWNING,
    CONF_IGNORE_SEASON,
    CONF_KIND,
    CONF_LEAST_OUT,
    CONF_LIFT_CHANGE,
    CONF_LIFT_INTERVAL,
    CONF_LIFT_MODE,
    CONF_LOWEST_POSITION,
    CONF_LOWEST_WHILE,
    CONF_MIN_ANGLE,
    CONF_OCCUPANCY_SENSORS,
    CONF_OPEN_DELAY,
    CONF_OPEN_DELAY_ENABLE,
    CONF_OPEN_LIMIT_AWNING_SENSOR,
    CONF_OPEN_LIMIT_SENSOR,
    CONF_OVERRIDE_ENABLED,
    CONF_OVERRIDE_END,
    CONF_OVERRIDE_MIN_MOVE,
    CONF_OVERRIDE_MIN_TILT,
    CONF_OVERRIDE_MINUTES,
    CONF_OVERRIDE_TIME,
    CONF_POSITION_GLASS_BOTTOM,
    CONF_POSITION_GLASS_TOP,
    CONF_PROFILE_SENSOR,
    CONF_RAIN_HOLD,
    CONF_RAIN_PROTECT,
    CONF_RAIN_SENSORS,
    CONF_RETILT_CHANGE,
    CONF_RETILT_INTERVAL,
    CONF_RULES,
    CONF_RULES_ADDED,
    CONF_RULES_CHANGED,
    CONF_RULES_REMOVED,
    CONF_SEASON_HYSTERESIS,
    CONF_SEASON_SENSOR,
    CONF_SEASON_THRESHOLD,
    CONF_SHADE_ACTION,
    CONF_SHADE_DELAY,
    CONF_SHADE_DELAY_ENABLE,
    CONF_SHADE_POSITION,
    CONF_SHADE_TILT,
    CONF_SHADED_BY,
    CONF_SLAT_SPACING,
    CONF_SLAT_WIDTH,
    CONF_SUN_SENSOR,
    CONF_TILT_CALIBRATION,
    CONF_TILT_MARGIN,
    CONF_TILT_MODE,
    CONF_TILT_REHOME,
    CONF_TILT_STEPS,
    CONF_TRAVEL_TIME,
    CONF_VALANCE_COVER,
    CONF_VALANCE_SENSOR,
    CONF_WIND_HOLD,
    CONF_WIND_SENSORS,
    CONF_WINDOW_SENSORS,
    DOMAIN,
    END_MINUTES,
    END_TARGET_CHANGE,
    END_TIME,
    KIND_AWNING,
    KIND_BLIND,
    LIFT_FIXED,
    LIFT_OPEN_LIMIT,
    MODES,
    RAW_SUFFIX,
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
    SUBENTRY_BLIND,
    TARGET_HOLD,
    TARGET_SHADE,
    TILT_BLOCK_SUN,
    TILT_FIXED,
    WRAPPER_SUFFIX,
)
from .controller import state_float
from .dashboard import take_edit_rules
from .rules import (
    CHANGEABLE,
    RECIPES,
    blind_rules,
    complete,
    default_rules,
    insert_index,
    move_to,
    new_rule_id,
    recipe_row,
)
from .schema import (
    BLOCK_SUN_DEFAULTS,
    OPEN_LIMIT_DEFAULTS,
    OVERRIDABLE_DEFAULTS,
    OVERRIDE_DEFAULTS,
    RULES_SCHEMA,
    SHADE_ACTION_DEFAULTS,
    SHADE_ACTION_SCHEMA,
    blind_settings,
    controller_options,
    override_end_choices,
    validate_blind_conditions,
)
from .testing import (
    F_END,
    F_EXECUTE,
    F_ROWS_OFF,
    F_ROWS_ON,
    F_SKIP_DELAYS,
    IN_HIGHEST_WHILE,
    IN_LOWEST_WHILE,
    IN_MODE,
    IN_OCCUPIED,
    IN_OPEN_LIMIT,
    IN_PROFILE_ANGLE,
    IN_RAIN,
    IN_SUN,
    IN_WINDOW,
    LIVE,
    OFF,
    ON,
    SECTION_INPUTS,
    SECTION_ROWS,
    SWITCH_INPUTS,
    UNKNOWN,
    UNKNOWN_INPUTS,
    TestInputs,
    TestResult,
    from_form,
)
from .wrapper import ERROR_OWN_COVER, can_hide, check_ids

_LOGGER = logging.getLogger(__name__)

TITLE = "Shade control"
CONF_COVERS = "covers"
CONF_USE_SUGGESTIONS = "use_suggestions"
CONF_RULE = "rule"
CONF_TO = "to"
CONF_RECIPE = "recipe"
CONF_RESET = "reset"
CONF_OWN_SHADE_ACTION = "own_shade_action"
CONF_YAML = "rules_yaml"

COVERS = selector.EntitySelector(
    selector.EntitySelectorConfig(domain="cover", multiple=True)
)
COVER = selector.EntitySelector(selector.EntitySelectorConfig(domain="cover"))
BINARY = selector.EntitySelector(
    selector.EntitySelectorConfig(domain=["binary_sensor", "input_boolean"])
)
BINARIES = selector.EntitySelector(
    selector.EntitySelectorConfig(
        domain=["binary_sensor", "input_boolean"], multiple=True
    )
)
SEASON_INPUT = selector.EntitySelector(
    selector.EntitySelectorConfig(
        domain=["sensor", "input_number", "binary_sensor", "input_boolean"]
    )
)
NUMERIC = selector.EntitySelector(
    selector.EntitySelectorConfig(domain=["sensor", "input_number"])
)
CONDITIONS = selector.ConditionSelector()
YAML = selector.ObjectSelector()
BOOL = selector.BooleanSelector()
TIME = selector.TimeSelector()
TEXT = selector.TextSelector()


def _number(
    lo: float, hi: float, step: float = 1, unit: str | None = None
) -> selector.NumberSelector:
    unit_kw = {} if unit is None else {"unit_of_measurement": unit}
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=lo, max=hi, step=step, mode=selector.NumberSelectorMode.BOX, **unit_kw
        )
    )


def _select(
    options: list[str], key: str, multiple: bool = False
) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            translation_key=key,
            multiple=multiple,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _labelled(
    options: list[tuple[str, str]], multiple: bool = False
) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                selector.SelectOptionDict(value=v, label=label) for v, label in options
            ],
            multiple=multiple,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


MINUTES = _number(0, 1440, 1, "min")
PERCENT = _number(0, 100, 1, "%")


def _opt(key: str, values: Mapping[str, Any]) -> vol.Optional:
    """An optional field prefilled with a value (if there is one)."""
    if values.get(key) is not None:
        return vol.Optional(key, description={"suggested_value": values[key]})
    return vol.Optional(key)


def _req(key: str, values: Mapping[str, Any], default: Any) -> vol.Required:
    """A required field with a default (the current value)."""
    value = values.get(key)
    return vol.Required(key, default=default if value is None else value)


def _dflt(key: str, values: Mapping[str, Any], default: Any) -> vol.Optional:
    """An optional field with a default (the current value): for forms with
    "Go back", which the frontend won't submit while a required field is
    empty."""
    value = values.get(key)
    return vol.Optional(key, default=default if value is None else value)


# --- suggestions -----------------------------------------------------------


def _norm(name: str | None) -> str:
    """A name for comparing: lower case, letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", (name or "").casefold())


def _cover_names(hass: HomeAssistant, cover: str) -> set[str]:
    """Names a cover goes by: its entity's, its device's, its state's."""
    names: set[str] = set()
    ent = er.async_get(hass).async_get(cover)
    if ent is not None:
        names |= {ent.name or "", ent.original_name or ""}
        if ent.device_id and (dev := dr.async_get(hass).async_get(ent.device_id)):
            names |= {dev.name_by_user or "", dev.name or ""}
    if state := hass.states.get(cover):
        names.add(str(state.attributes.get("friendly_name", "")))
    return {_norm(n) for n in names} - {""}


def _area_of(hass: HomeAssistant, entity_id: str) -> str | None:
    ent = er.async_get(hass).async_get(entity_id)
    if ent is None:
        return None
    if ent.area_id:
        return ent.area_id
    if ent.device_id and (dev := dr.async_get(hass).async_get(ent.device_id)):
        return dev.area_id
    return None


# sun_exposure's entities a blind can use: unique id suffix -> domain (the
# calendar shares the binary sensor's unique id, so the domain matters)
SUN_EXPOSURE_ENTITIES = {
    "sunshine": "binary_sensor",
    "clear_sky_sun": "binary_sensor",
    "profile_angle": "sensor",
    "clear_sky_open_limit": "sensor",
    "open_limit_with_awning": "sensor",
}


def _public_ids(hass: HomeAssistant, cover: str) -> set[str]:
    """Other IDs the same cover may go by: a hidden original's old ID (now
    its paced cover's), a shown original's paced cover."""
    return {cover.removesuffix(RAW_SUFFIX), cover + WRAPPER_SUFFIX}


def _sun_exposure_awning(hass: HomeAssistant, covers: set[str]) -> dict[str, str]:
    """sun_exposure's awning for a cover (its Clear-sky extension names the
    cover): the extension sensor, its Sunshine as the sun sensor and its
    Clear-sky awning needed as the open-delay enable, and with a motorised
    valance its sensor and cover. Empty if there is none."""
    registry = er.async_get(hass)
    for ent in registry.entities.values():
        if (
            ent.platform != "sun_exposure"
            or ent.disabled
            or not (ent.unique_id or "").startswith("awning_")
            or not ent.unique_id.endswith("_clear_sky_extension")
        ):
            continue
        state = hass.states.get(ent.entity_id)
        if state is None or state.attributes.get("cover") not in covers:
            continue
        found = {CONF_EXTENSION_SENSOR: ent.entity_id}
        prefix = ent.unique_id.removesuffix("_clear_sky_extension")
        for key, suffix in (
            (CONF_SUN_SENSOR, "sunshine"),
            (CONF_OPEN_DELAY_ENABLE, "clear_sky_awning_needed"),
        ):
            entity_id = registry.async_get_entity_id(
                "binary_sensor", "sun_exposure", f"{prefix}_{suffix}"
            )
            if entity_id and not registry.async_get(entity_id).disabled:
                found[key] = entity_id
        valance = state.attributes.get("valance_cover")
        if valance and (
            sensor := registry.async_get_entity_id(
                "sensor", "sun_exposure", f"{prefix}_clear_sky_valance"
            )
        ):
            found[CONF_VALANCE_SENSOR] = sensor
            found[CONF_VALANCE_COVER] = valance
        return found
    return {}


def _sun_exposure_windows(hass: HomeAssistant) -> dict[str, dict[str, str]]:
    """sun_exposure's windows: name -> {suffix: entity id}, from the unique
    ids (sun_exposure_<name>_<suffix>). Disabled entities are left out: they
    never have a value."""
    windows: dict[str, dict[str, str]] = {}
    pattern = re.compile(rf"^sun_exposure_(.+)_({'|'.join(SUN_EXPOSURE_ENTITIES)})$")
    for ent in er.async_get(hass).entities.values():
        if ent.platform != "sun_exposure" or not ent.unique_id or ent.disabled:
            continue
        match = pattern.match(ent.unique_id)
        if match and ent.domain == SUN_EXPOSURE_ENTITIES[match.group(2)]:
            windows.setdefault(match.group(1), {})[match.group(2)] = ent.entity_id
    return windows


def _window_for(
    windows: dict[str, dict[str, str]], names: set[str]
) -> dict[str, str] | None:
    """The window named like the cover; else the one whose name is part of
    the cover's ("Dining room awning" -> "Dining room"), the longest if
    several are, and only if that's unambiguous."""
    for name, window in windows.items():
        if _norm(name) in names:
            return window
    contained = sorted(
        (
            (len(_norm(name)), name)
            for name in windows
            if _norm(name) and any(_norm(name) in n for n in names)
        ),
        reverse=True,
    )
    if contained and (len(contained) == 1 or contained[0][0] > contained[1][0]):
        return windows[contained[0][1]]
    return None


# Binary sensors suggested by their device class: window sensors in the
# cover's area or on its device, occupancy sensors in its area (motion
# sensors flicker too much to suggest without the user deciding).
WINDOW_CLASSES = {"window", "door", "opening"}
OCCUPANCY_CLASSES = {"occupancy", "presence"}
# Never a sun sensor
NOT_SUN_CLASSES = WINDOW_CLASSES | OCCUPANCY_CLASSES | {"motion", "moisture"}


def _device_class(hass: HomeAssistant, ent: er.RegistryEntry) -> str | None:
    if ent.device_class or ent.original_device_class:
        return ent.device_class or ent.original_device_class
    state = hass.states.get(ent.entity_id)
    return state.attributes.get(ATTR_DEVICE_CLASS) if state else None


def _room_sensors(hass: HomeAssistant, cover: str) -> dict[str, list[str]]:
    """Window and occupancy sensors for a cover, by device class."""
    area = _area_of(hass, cover)
    cover_ent = er.async_get(hass).async_get(cover)
    device = cover_ent.device_id if cover_ent else None
    window: list[str] = []
    occupancy: list[str] = []
    for ent in er.async_get(hass).entities.values():
        if ent.domain != "binary_sensor" or ent.disabled:
            continue
        device_class = _device_class(hass, ent)
        if device_class not in WINDOW_CLASSES | OCCUPANCY_CLASSES:
            continue
        in_area = area is not None and _area_of(hass, ent.entity_id) == area
        if device_class in WINDOW_CLASSES and (
            in_area or (device and ent.device_id == device)
        ):
            window.append(ent.entity_id)
        elif device_class in OCCUPANCY_CLASSES and in_area:
            occupancy.append(ent.entity_id)
    result: dict[str, list[str]] = {}
    if window:
        result[CONF_WINDOW_SENSORS] = sorted(window)
    if occupancy:
        result[CONF_OCCUPANCY_SENSORS] = sorted(occupancy)
    return result


def suggest(hass: HomeAssistant, cover: str) -> dict[str, Any]:
    """Settings suggested for a cover: kind, sun sensor, open-delay enable,
    profile-angle and open-limit sensors, window and occupancy sensors."""
    result: dict[str, Any] = {
        CONF_KIND: _kind_of(hass, cover),
        **_room_sensors(hass, cover),
    }
    names = _cover_names(hass, cover)
    area = _area_of(hass, cover)
    if result[CONF_KIND] == KIND_AWNING:
        awning = _sun_exposure_awning(hass, {cover, *_public_ids(hass, cover)})
        result.update(awning)
        if awning:
            # It shades several windows and areas: not one window's sensors
            return result
    windows = _sun_exposure_windows(hass)
    match = _window_for(windows, names)
    if match is None and area is not None:
        in_area = [
            w
            for w in windows.values()
            if (e := w.get("sunshine") or w.get("clear_sky_sun"))
            and _area_of(hass, e) == area
        ]
        if len(in_area) == 1:
            match = in_area[0]
    if match is not None:
        for key, suffix in (
            (CONF_SUN_SENSOR, "sunshine"),
            (CONF_OPEN_DELAY_ENABLE, "clear_sky_sun"),
            (CONF_PROFILE_SENSOR, "profile_angle"),
            (CONF_OPEN_LIMIT_SENSOR, "clear_sky_open_limit"),
            (CONF_OPEN_LIMIT_AWNING_SENSOR, "open_limit_with_awning"),
        ):
            if suffix in match:
                result[key] = match[suffix]
        # Under an awning: the awnings' covers (sun_exposure names them)
        if with_awning := match.get("open_limit_with_awning"):
            state = hass.states.get(with_awning)
            if state is not None and (covers := state.attributes.get("awning_covers")):
                result[CONF_SHADED_BY] = list(covers)
        if CONF_SUN_SENSOR not in result and "clear_sky_sun" in match:
            result[CONF_SUN_SENSOR] = match["clear_sky_sun"]
        return result
    # Without sun_exposure: a binary sensor on a device with the cover's
    # name, or the only one in the cover's area.
    devices = dr.async_get(hass)
    named: list[str] = []
    in_area: list[str] = []
    for ent in er.async_get(hass).entities.values():
        if (
            ent.domain != "binary_sensor"
            or ent.disabled
            or _device_class(hass, ent) in NOT_SUN_CLASSES
        ):
            continue
        dev = devices.async_get(ent.device_id) if ent.device_id else None
        if dev is not None and _norm(dev.name_by_user or dev.name) in names:
            named.append(ent.entity_id)
        elif area is not None and (ent.area_id or (dev and dev.area_id)) == area:
            in_area.append(ent.entity_id)
    if len(named) == 1:
        result[CONF_SUN_SENSOR] = named[0]
    elif not named and len(in_area) == 1:
        result[CONF_SUN_SENSOR] = in_area[0]
    return result


def _kind_of(hass: HomeAssistant, cover: str) -> str:
    state = hass.states.get(cover)
    if (
        state is not None
        and state.attributes.get(ATTR_DEVICE_CLASS) == CoverDeviceClass.AWNING
    ):
        return KIND_AWNING
    return KIND_BLIND


def _supports(
    hass: HomeAssistant, cover: str | None, feature: CoverEntityFeature
) -> bool:
    state = hass.states.get(cover or "")
    if state is None:
        return False
    return bool(int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0)) & feature)


def _supports_tilt(hass: HomeAssistant, cover: str | None) -> bool:
    return _supports(hass, cover, CoverEntityFeature.SET_TILT_POSITION)


def _cover_title(hass: HomeAssistant, cover: str) -> str:
    state = hass.states.get(cover)
    if state is not None and state.name:
        return state.name
    return split_entity_id(cover)[1].replace("_", " ").title()


def blind_data(
    hass: HomeAssistant, cover: str, use_suggestions: bool = True, hide: bool = False
) -> dict[str, Any]:
    """A new blind's data for bulk add; hide the original only if asked
    and it can be done."""
    data: dict[str, Any] = {
        CONF_COVER: cover,
        CONF_HIDE_ORIGINAL: hide and can_hide(hass, cover),
    }
    suggestion = suggest(hass, cover)
    data[CONF_KIND] = suggestion[CONF_KIND]
    if use_suggestions:
        data.update({k: v for k, v in suggestion.items() if k != CONF_KIND})
    return data


def _matches_table(hass: HomeAssistant, covers: list[str]) -> str:
    """What was matched for each cover: the rows of a Markdown table (its
    header is in the translations)."""
    lines = []
    for cover in covers:
        s = suggest(hass, cover)
        cells = [cover, s[CONF_KIND]] + [
            s.get(key, "–")
            for key in (
                CONF_SUN_SENSOR,
                CONF_OPEN_DELAY_ENABLE,
                CONF_PROFILE_SENSOR,
                CONF_OPEN_LIMIT_SENSOR,
            )
        ]
        cells += [
            ", ".join(s.get(key, [])) or "–"
            for key in (CONF_WINDOW_SENSORS, CONF_OCCUPANCY_SENSORS)
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


# Bulk add: hiding the originals is a choice, off by default
CONFIRM_BLINDS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USE_SUGGESTIONS, default=True): BOOL,
        vol.Required(CONF_HIDE_ORIGINAL, default=False): BOOL,
    }
)


def _new_subentries(
    hass: HomeAssistant, covers: list[str], use: bool, taken: set[str], hide: bool
) -> list[dict[str, Any]]:
    return [
        {
            "subentry_type": SUBENTRY_BLIND,
            "data": blind_data(hass, cover, use, hide),
            "title": _cover_title(hass, cover),
            "unique_id": cover,
        }
        for cover in dict.fromkeys(covers)
        if cover not in taken
    ]


# --- conditions ------------------------------------------------------------


async def _validate_conditions(hass: HomeAssistant, value: Any) -> list[Any]:
    """Conditions as stored, after a full check (raises vol.Invalid)."""
    if value in (None, "", []):
        return []
    if not isinstance(value, list):
        value = [value]
    try:
        await condition.async_validate_conditions_config(
            hass, cv.CONDITIONS_SCHEMA(copy.deepcopy(value))
        )
    except (HomeAssistantError, vol.Invalid) as err:
        raise vol.Invalid(str(err)) from err
    return value


async def validate_rules(hass: HomeAssistant, rules: Any) -> list[dict[str, Any]]:
    """A rule list from YAML: schema, then every condition (raises
    vol.Invalid with a readable message)."""
    raw = rules if isinstance(rules, list) else [rules]
    for rule in raw:
        if isinstance(rule, dict) and not rule.get(RULE_ID):
            rule[RULE_ID] = new_rule_id()
    try:
        parsed = RULES_SCHEMA(copy.deepcopy(raw))
    except vol.Invalid as err:
        raise vol.Invalid(f"rule list: {err}") from err
    for original, rule in zip(raw, parsed, strict=True):
        for key in (RULE_CONDITIONS, RULE_WAIT_WHILE, RULE_KEEP_WHILE):
            if original.get(key):
                try:
                    await _validate_conditions(hass, original[key])
                except vol.Invalid as err:
                    name = rule.get(RULE_NAME) or rule[RULE_ID]
                    raise vol.Invalid(f"rule '{name}', {key}: {err}") from err
    # Store what the user wrote (the parsed form holds Python objects).
    return [
        {k: v for k, v in original.items() if v not in (None, "")} for original in raw
    ]


# Texts for a row's own shade action in the rule labels
# (selector.rule_label in translations/; English fallback)
RULE_LABEL_TEXTS = {
    "own_action": "own action: {action}",
    "awnings": "awnings: {action}",
    "ignore_awning": "ignores the awning",
    "position": "position {position} %",
    "lift_tilt": "lift {lift} %, tilt {tilt} %",
    "lift_open_limit": "lift follows the open limit",
    "tilt_block_sun": "tilt blocks the sun",
    "at_top": "At the top",
    "after": "After {row}",
}

LabelTexts = Mapping[str, str]


async def _label_texts(hass: HomeAssistant) -> LabelTexts:
    """The selector translations the rule labels use."""
    return await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )


def _own_action_text(action: Mapping[str, Any] | None, texts: LabelTexts) -> str:
    """A row's own shade action in a few words; empty if it has none."""
    if not action:
        return ""
    prefix = f"component.{DOMAIN}.selector"

    def text(key: str) -> str:
        return texts.get(f"{prefix}.rule_label.options.{key}", RULE_LABEL_TEXTS[key])

    def option(selector_key: str, value: str) -> str:
        # Without its explanation: "Favourite position (stop)"
        return texts.get(f"{prefix}.{selector_key}.options.{value}", value).split(" (")[
            0
        ]

    parts = []
    blind_action = action.get(CONF_SHADE_ACTION)
    if blind_action == ACTION_POSITION:
        parts.append(
            text("position").format(position=action.get(CONF_SHADE_POSITION, "?"))
        )
    elif blind_action == ACTION_TILT:
        lift: list[str] = []
        if action.get(CONF_LIFT_MODE) == LIFT_OPEN_LIMIT:
            lift.append(text("lift_open_limit"))
        if action.get(CONF_TILT_MODE) == TILT_BLOCK_SUN:
            lift.append(text("tilt_block_sun"))
        if not lift:
            lift.append(
                text("lift_tilt").format(
                    lift=action.get(CONF_SHADE_POSITION, "?"),
                    tilt=action.get(CONF_SHADE_TILT, "?"),
                )
            )
        parts.append(", ".join(lift))
    elif blind_action:
        parts.append(option("shade_action", blind_action))
    awning_action = action.get(CONF_AWNING_ACTION)
    if awning_action == ACTION_POSITION:
        awning = text("position").format(position=action.get(CONF_AWNING_POSITION, "?"))
        parts.append(text("awnings").format(action=awning))
    elif awning_action:
        parts.append(
            text("awnings").format(action=option("awning_action", awning_action))
        )
    if action.get(CONF_IGNORE_AWNING):
        parts.append(text("ignore_awning"))
    return text("own_action").format(action="; ".join(parts)) if parts else ""


def _place_options(
    rules: list[dict[str, Any]], texts: LabelTexts | None = None
) -> list[tuple[str, str]]:
    """Where a row can go: at the top, or after one of the rows."""
    texts = texts or {}
    prefix = f"component.{DOMAIN}.selector.rule_label.options"
    top = texts.get(f"{prefix}.at_top", RULE_LABEL_TEXTS["at_top"])
    after = texts.get(f"{prefix}.after", RULE_LABEL_TEXTS["after"])
    return [(TOP, top)] + [
        (r[RULE_ID], after.format(row=_rule_label(i, r, texts)))
        for i, r in enumerate(rules)
    ]


def _place(value: str | None) -> str:
    """A place list's choice as a rule id ("": the top)."""
    return "" if value in (None, TOP) else value


def _rule_label(
    index: int, rule: Mapping[str, Any], texts: LabelTexts | None = None
) -> str:
    """One row: number, name, target (translated) and its own shade action."""
    texts = texts or {}
    name = rule.get(RULE_NAME) or rule[RULE_ID]
    target = rule.get(RULE_TARGET) or TARGET_HOLD
    # The selector's name without its explanation: "Hold (send nothing)"
    target_name = texts.get(
        f"component.{DOMAIN}.selector.target.options.{target}", target
    ).split(" (")[0]
    label = f"{index + 1}. {name} → {target_name}"
    if target == TARGET_SHADE and (
        own := _own_action_text(rule.get("shade_action"), texts)
    ):
        label += f" ({own})"
    return label


def _rules_text(rules: list[dict[str, Any]], texts: LabelTexts | None = None) -> str:
    """The rules as one Markdown numbered list ("- 3. …" would be a bullet
    holding a list of its own, which the frontend numbers 1)."""
    return "\n".join(_rule_label(i, r, texts) for i, r in enumerate(rules))


# The preview's texts (selector.preview in translations/; English fallback)
PREVIEW_TEXTS = {
    "saved": (
        "With the sensors and entities as they are now, your blinds get these targets:"
    ),
    "unsaved": (
        "With the sensors and entities as they are now and your unsaved "
        "changes, your blinds would get these targets (waits not counted):"
    ),
    "blind_saved": "With the sensors and entities as they are now, this blind gets:",
    "blind_unsaved": (
        "With the sensors and entities as they are now and your unsaved "
        "changes, this blind would get (waits not counted):"
    ),
    "rule": "rule {number} ({name})",
    "rule_changed": "rule {number} ({name}, changed for this blind)",
    "own_rule": "this blind's own row ({name})",
    "no_rule": "no rule",
    "no_blinds": "(no blinds running)",
    "simulation": "{target} (simulation)",
}


async def _preview(
    hass: HomeAssistant, entry: ConfigEntry, rules: list[dict[str, Any]]
) -> str:
    """Which rule wins for each blind with the current states. For the
    saved list that's what the blinds decided; for an unsaved one (the
    options flow's draft) it's worked out without waits. Rows are numbered
    as in the controller's list shown above; a blind's own rows and rows it
    changed are marked."""
    texts = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.selector"

    def text(key: str) -> str:
        return texts.get(f"{prefix}.preview.options.{key}", PREVIEW_TEXTS[key])

    def target_name(target: str, simulated: bool) -> str:
        name = texts.get(f"{prefix}.target.options.{target}", target)
        return text("simulation").format(target=name) if simulated else name

    controller = getattr(entry, "runtime_data", None)
    blinds = getattr(controller, "blinds", None)
    if not blinds:
        return text("no_blinds")
    saved = complete(controller_options(entry.options).get(CONF_RULES))
    unsaved = complete(rules) != saved
    lines = [text("unsaved" if unsaved else "saved")]
    numbers = {r[RULE_ID]: i + 1 for i, r in enumerate(complete(rules))}
    for blind in blinds.values():
        if unsaved:
            decision, target = await blind.async_preview(rules)
        else:
            decision, target = blind.decision, blind.target
        if decision.rule is not None:
            rule_id = decision.rule[RULE_ID]
            name = decision.rule.get(RULE_NAME) or rule_id
            changed = blind.settings.get(CONF_RULES_CHANGED) or {}
            if rule_id not in numbers:
                rule = text("own_rule").format(name=name)
            else:
                key = "rule_changed" if rule_id in changed else "rule"
                rule = text(key).format(number=numbers[rule_id], name=name)
        else:
            rule = text("no_rule")
        simulated = decision.simulation is not None
        lines.append(f"- {blind.name}: {rule} → {target_name(target, simulated)}")
    return "\n".join(lines)


# The texts about stale rule differences (selector.stale_rules in
# translations/; English fallback)
STALE_TEXTS = {
    "intro": (
        "**Differences for rows the controller's list no longer has.** "
        "They don't apply and are removed when you save:"
    ),
    "removed": "Leave out row {id}",
    "changed": "Changes to row {id}",
    "after": "Extra row {name}: placed after row {id}, now in the default place",
}


def _without_stale(
    data: Mapping[str, Any], controller_ids: set[str]
) -> tuple[dict[str, Any], list[tuple[str, dict[str, str]]]]:
    """A blind's rule differences without those for rows the controller's
    list no longer has, and what was dropped: (kind, text values)."""
    result = dict(data)
    stale: list[tuple[str, dict[str, str]]] = []
    # Typed input may not be valid yet: only well-formed parts are looked at
    if isinstance(data.get(CONF_RULES_REMOVED), list):
        removed = list(data[CONF_RULES_REMOVED])
        stale += [("removed", {"id": r}) for r in removed if r not in controller_ids]
        result[CONF_RULES_REMOVED] = [r for r in removed if r in controller_ids]
    if isinstance(data.get(CONF_RULES_CHANGED), dict):
        changed = dict(data[CONF_RULES_CHANGED])
        stale += [("changed", {"id": r}) for r in changed if r not in controller_ids]
        result[CONF_RULES_CHANGED] = {
            r: f for r, f in changed.items() if r in controller_ids
        }
    if isinstance(data.get(CONF_RULES_ADDED), list) and all(
        isinstance(row, dict) for row in data[CONF_RULES_ADDED]
    ):
        added = [dict(row) for row in data[CONF_RULES_ADDED]]
        anchors = controller_ids | {row.get(RULE_ID) for row in added}
        for row in added:
            after = row.get(RULE_AFTER)
            if after and after not in anchors:
                name = row.get(RULE_NAME) or row.get(RULE_ID) or ""
                stale.append(("after", {"id": after, "name": name}))
                del row[RULE_AFTER]
        result[CONF_RULES_ADDED] = added
    return {k: v for k, v in result.items() if v}, stale


async def _stale_text(
    hass: HomeAssistant, stale: list[tuple[str, dict[str, str]]]
) -> str:
    """The stale differences as a Markdown list ("" if there are none)."""
    if not stale:
        return ""
    texts = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )

    def text(key: str) -> str:
        return texts.get(
            f"component.{DOMAIN}.selector.stale_rules.options.{key}", STALE_TEXTS[key]
        )

    lines = [text("intro")]
    lines += [f"- {text(kind).format(**values)}" for kind, values in stale]
    return "\n".join(lines)


# The marks in a blind's rule list (selector.blind_rules in translations/;
# English fallback)
BLIND_RULE_TEXTS = {
    "own": "(own version)",
    "extra": "(this blind only)",
    "left_out": "Left out: {names}",
}


def _own_version(rule: Mapping[str, Any]) -> dict[str, Any]:
    """A blind's own version of a controller row: every field, so later
    changes to the controller's row don't apply."""
    version: dict[str, Any] = {key: rule.get(key) for key in CHANGEABLE}
    for key in (
        RULE_BLIND_CONDITIONS,
        RULE_MODES,
        RULE_CONDITIONS,
        RULE_WAIT_WHILE,
        RULE_KEEP_WHILE,
    ):
        version[key] = list(version[key] or [])
    version[RULE_BLIND_DELAYS] = bool(version[RULE_BLIND_DELAYS])
    version[RULE_KEEP_UNTIL_RAISED] = bool(version[RULE_KEEP_UNTIL_RAISED])
    return version


# Going back: a choice in pick dialogs, a checkbox in forms (HA's dialogs
# have no back button)
BACK = "back"
# "At the top" in place lists: the frontend can't select an empty value
TOP = "__top__"
CONF_GO_BACK = "go_back"
GO_BACK_FIELD = {vol.Required(CONF_GO_BACK, default=False): BOOL}


async def _with_back(
    hass: HomeAssistant, options: list[tuple[str, str]]
) -> selector.SelectSelector:
    """A pick list with "← Back" as its last choice."""
    texts = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    label = texts.get(f"component.{DOMAIN}.selector.navigation.options.back", "← Back")
    return _labelled([*options, (BACK, label)])


# --- forms -----------------------------------------------------------------


def _settings_schema(values: Mapping[str, Any]) -> vol.Schema:
    """The controller's settings, one section per topic."""
    sections: dict[str, dict[vol.Marker, Any]] = {
        "season_section": {
            _opt(CONF_SEASON_SENSOR, values): SEASON_INPUT,
            _req(CONF_SEASON_THRESHOLD, values, 16.0): _number(-30, 50, 0.5, "°C"),
            _req(CONF_SEASON_HYSTERESIS, values, 1.0): _number(0, 10, 0.1, "K"),
        },
        "hot_section": {
            _opt(CONF_HOT_SENSOR, values): SEASON_INPUT,
            _req(CONF_HOT_THRESHOLD, values, 20.0): _number(-30, 60, 0.5, "°C"),
            _req(CONF_HOT_HYSTERESIS, values, 1.0): _number(0, 10, 0.1, "K"),
        },
        "wind_section": {
            _opt(CONF_WIND_SENSORS, values): BINARIES,
            _req(CONF_WIND_HOLD, values, 10): MINUTES,
        },
        "rain_section": {
            _opt(CONF_RAIN_SENSORS, values): BINARIES,
            _req(CONF_RAIN_HOLD, values, 30): MINUTES,
        },
        "occupancy_section": {
            _opt(CONF_OCCUPANCY_SENSORS, values): BINARIES,
        },
        "delay_section": {
            _req(CONF_SHADE_DELAY, values, 0): MINUTES,
            _req(CONF_OPEN_DELAY, values, 15): MINUTES,
        },
        "command_section": {
            _req(CONF_COMMAND_GAP, values, 2.0): _number(0, 10, 0.1, "s"),
        },
    }
    return vol.Schema(
        {
            vol.Required(name): section(vol.Schema(fields))
            for name, fields in sections.items()
        }
    )


def _flat(user_input: Mapping[str, Any], keep: str = "") -> dict[str, Any]:
    """A form's input with its sections' fields at the top level (but the
    section keep)."""
    flat: dict[str, Any] = {}
    for key, value in user_input.items():
        if isinstance(value, dict) and key != keep:
            flat.update(value)
        else:
            flat[key] = value
    return flat


def _shade_action_fields(
    values: Mapping[str, Any], tilt: bool = True
) -> dict[vol.Marker, Any]:
    actions = BLIND_ACTIONS if tilt else [a for a in BLIND_ACTIONS if a != "tilt"]
    return {
        _dflt(CONF_SHADE_ACTION, values, ACTION_CLOSE): _select(
            actions, "shade_action"
        ),
        _dflt(CONF_SHADE_POSITION, values, 0): PERCENT,
        _dflt(CONF_SHADE_TILT, values, 50): PERCENT,
        _dflt(CONF_TILT_MODE, values, TILT_FIXED): _select(
            [TILT_FIXED, TILT_BLOCK_SUN], "tilt_mode"
        ),
        _dflt(CONF_LIFT_MODE, values, LIFT_FIXED): _select(
            [LIFT_FIXED, LIFT_OPEN_LIMIT], "lift_mode"
        ),
        _dflt(CONF_AWNING_ACTION, values, "open"): _select(
            AWNING_ACTIONS, "awning_action"
        ),
        _dflt(CONF_AWNING_POSITION, values, 50): PERCENT,
        _dflt(CONF_IGNORE_AWNING, values, False): BOOL,
    }


# The forms ask for a choice first and then only for the values it needs:
# a form can't show or hide fields while it is open.

# A blind's shade action as one choice: action, lift mode, tilt mode
CONF_SHADE_CHOICE = "shade_choice"
SHADE_CHOICES: dict[str, tuple[str, str | None, str | None]] = {
    "favourite": (ACTION_FAVOURITE, None, None),
    "close": (ACTION_CLOSE, None, None),
    "position": (ACTION_POSITION, LIFT_FIXED, None),
    "position_open_limit": (ACTION_POSITION, LIFT_OPEN_LIMIT, None),
    "tilt": (ACTION_TILT, LIFT_FIXED, TILT_FIXED),
    "tilt_block_sun": (ACTION_TILT, LIFT_FIXED, TILT_BLOCK_SUN),
    "tilt_open_limit": (ACTION_TILT, LIFT_OPEN_LIMIT, TILT_FIXED),
    "tilt_open_limit_block_sun": (ACTION_TILT, LIFT_OPEN_LIMIT, TILT_BLOCK_SUN),
}
# Manual override as one choice: off, or when it ends
CONF_OVERRIDE_CHOICE = "manual_override"
OVERRIDE_OFF = "off"


def _lifts(values: Mapping[str, Any]) -> bool:
    return values.get(CONF_SHADE_ACTION) in (ACTION_POSITION, ACTION_TILT)


def _tilts(values: Mapping[str, Any]) -> bool:
    return values.get(CONF_SHADE_ACTION) == ACTION_TILT


def _shade_choice(values: Mapping[str, Any], choices: list[str]) -> str:
    action = values.get(CONF_SHADE_ACTION, ACTION_CLOSE)
    lift = values.get(CONF_LIFT_MODE, LIFT_FIXED) if _lifts(values) else None
    tilt = values.get(CONF_TILT_MODE, TILT_FIXED) if _tilts(values) else None
    for key in choices:
        if SHADE_CHOICES[key] == (action, lift, tilt):
            return key
    return choices[0]


def _apply_shade_choice(choice: str, values: dict[str, Any]) -> None:
    """Set action, lift mode and tilt mode; a mode the action doesn't use
    keeps its value."""
    action, lift, tilt = SHADE_CHOICES[choice]
    values[CONF_SHADE_ACTION] = action
    if lift:
        values[CONF_LIFT_MODE] = lift
    if tilt:
        values[CONF_TILT_MODE] = tilt


def _shade_choice_field(
    values: Mapping[str, Any], tilt: bool = True
) -> dict[vol.Marker, Any]:
    choices = [k for k, c in SHADE_CHOICES.items() if tilt or c[0] != ACTION_TILT]
    return {
        vol.Required(CONF_SHADE_CHOICE, default=_shade_choice(values, choices)): (
            _select(choices, CONF_SHADE_CHOICE)
        )
    }


def _override_choice(values: Mapping[str, Any]) -> str:
    return (
        values.get(CONF_OVERRIDE_END, END_TARGET_CHANGE)
        if values.get(CONF_OVERRIDE_ENABLED, True)
        else OVERRIDE_OFF
    )


def _override_choice_field(values: Mapping[str, Any]) -> dict[vol.Marker, Any]:
    return {
        vol.Required(CONF_OVERRIDE_CHOICE, default=_override_choice(values)): _select(
            [OVERRIDE_OFF, *override_end_choices()], CONF_OVERRIDE_CHOICE
        )
    }


def _apply_choices(user_input: Mapping[str, Any], values: dict[str, Any]) -> None:
    """Shade and override choices from a form into the settings."""
    if choice := user_input.get(CONF_SHADE_CHOICE):
        _apply_shade_choice(choice, values)
    if action := user_input.get(CONF_AWNING_ACTION):
        values[CONF_AWNING_ACTION] = action
    if choice := user_input.get(CONF_OVERRIDE_CHOICE):
        values[CONF_OVERRIDE_ENABLED] = choice != OVERRIDE_OFF
        if choice != OVERRIDE_OFF:
            values[CONF_OVERRIDE_END] = choice


def _value_marker(
    key: str,
    values: Mapping[str, Any],
    default: Any,
    own: Mapping[str, Any] | None,
) -> vol.Marker:
    """Required with the current value; for a blind (own given), optional
    with only its own value: empty follows the controller."""
    return _req(key, values, default) if own is None else _opt(key, own)


def _position_fields(
    values: Mapping[str, Any],
    *,
    blinds: bool,
    awnings: bool,
    own: Mapping[str, Any] | None = None,
) -> dict[vol.Marker, Any]:
    """The fixed positions the chosen shade actions need."""
    fields: dict[vol.Marker, Any] = {}
    if blinds and _lifts(values) and values.get(CONF_LIFT_MODE) == LIFT_FIXED:
        fields[_value_marker(CONF_SHADE_POSITION, values, 0, own)] = PERCENT
    if blinds and _tilts(values) and values.get(CONF_TILT_MODE) == TILT_FIXED:
        fields[_value_marker(CONF_SHADE_TILT, values, 50, own)] = PERCENT
    if awnings and values.get(CONF_AWNING_ACTION) == ACTION_POSITION:
        fields[_value_marker(CONF_AWNING_POSITION, values, 50, own)] = PERCENT
    return fields


def _override_value_fields(
    values: Mapping[str, Any], own: Mapping[str, Any] | None = None
) -> dict[vol.Marker, Any]:
    """What the chosen manual override needs."""
    if not values.get(CONF_OVERRIDE_ENABLED, True):
        return {}
    fields: dict[vol.Marker, Any] = {}
    end = values.get(CONF_OVERRIDE_END)
    if end == END_MINUTES:
        fields[_value_marker(CONF_OVERRIDE_MINUTES, values, 60, own)] = MINUTES
    elif end == END_TIME:
        fields[_value_marker(CONF_OVERRIDE_TIME, values, "07:00:00", own)] = TIME
    fields[_value_marker(CONF_OVERRIDE_MIN_MOVE, values, 15, own)] = PERCENT
    fields[_value_marker(CONF_OVERRIDE_MIN_TILT, values, 50, own)] = PERCENT
    fields[_value_marker(CONF_TRAVEL_TIME, values, 120, own)] = _number(0, 600, 1, "s")
    return fields


# A blind follows the controller for each setting it has no value of its
# own for: in a choice that is FOLLOW, in a number field it's empty.
FOLLOW = "default"
SHADE_CHOICE_KEYS = (CONF_SHADE_ACTION, CONF_LIFT_MODE, CONF_TILT_MODE)
OVERRIDE_CHOICE_KEYS = (CONF_OVERRIDE_ENABLED, CONF_OVERRIDE_END)


def _apply_own_choices(user_input: Mapping[str, Any], own: dict[str, Any]) -> None:
    """A blind's shade and override choices into its own values."""
    if choice := user_input.get(CONF_SHADE_CHOICE):
        own_choice = (None, None, None) if choice == FOLLOW else SHADE_CHOICES[choice]
        for key, value in zip(SHADE_CHOICE_KEYS, own_choice, strict=True):
            if value is None:
                own.pop(key, None)
            else:
                own[key] = value
    if action := user_input.get(CONF_AWNING_ACTION):
        if action == FOLLOW:
            own.pop(CONF_AWNING_ACTION, None)
        else:
            own[CONF_AWNING_ACTION] = action
    if choice := user_input.get(CONF_OVERRIDE_CHOICE):
        for key in OVERRIDE_CHOICE_KEYS:
            own.pop(key, None)
        if choice != FOLLOW:
            own[CONF_OVERRIDE_ENABLED] = choice != OVERRIDE_OFF
            if choice != OVERRIDE_OFF:
                own[CONF_OVERRIDE_END] = choice


def _shown(value: Any) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


async def _controller_defaults(
    hass: HomeAssistant, controller: Mapping[str, Any]
) -> dict[str, str]:
    """The controller's current values, for the blind form's texts
    ("Empty: the controller's, now …")."""
    texts = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )

    def label(selector_key: str, option: str) -> str:
        return texts.get(
            f"component.{DOMAIN}.selector.{selector_key}.options.{option}", option
        )

    placeholders = {
        f"{key}_default": _shown(controller[key])
        for key in (
            CONF_SHADE_DELAY,
            CONF_OPEN_DELAY,
            CONF_SHADE_POSITION,
            CONF_SHADE_TILT,
            CONF_AWNING_POSITION,
            CONF_OVERRIDE_MINUTES,
            CONF_OVERRIDE_MIN_MOVE,
            CONF_OVERRIDE_MIN_TILT,
            CONF_TRAVEL_TIME,
            *(k for k in BLOCK_SUN_DEFAULTS if k != CONF_TILT_CALIBRATION),
            *OPEN_LIMIT_DEFAULTS,
        )
    }
    placeholders[f"{CONF_TILT_CALIBRATION}_default"] = _calibration_text(
        controller[CONF_TILT_CALIBRATION]
    )
    placeholders[f"{CONF_OVERRIDE_TIME}_default"] = str(controller[CONF_OVERRIDE_TIME])[
        :5
    ]
    placeholders[f"{CONF_SHADE_CHOICE}_default"] = label(
        CONF_SHADE_CHOICE, _shade_choice(controller, list(SHADE_CHOICES))
    )
    placeholders[f"{CONF_AWNING_ACTION}_default"] = label(
        "awning_action", controller[CONF_AWNING_ACTION]
    )
    placeholders[f"{CONF_OVERRIDE_CHOICE}_default"] = label(
        CONF_OVERRIDE_CHOICE, _override_choice(controller)
    )
    return placeholders


def _rule_schema(
    values: Mapping[str, Any],
    rules: list[dict[str, Any]],
    *,
    new: bool,
    place: bool | None = None,
    texts: LabelTexts | None = None,
) -> vol.Schema:
    """The row form; place: ask where it goes (default: for a new row)."""
    fields: dict[vol.Marker, Any] = {
        **GO_BACK_FIELD,
        _opt(RULE_NAME, values): TEXT,
        vol.Required("when_section"): section(
            vol.Schema(
                {
                    _opt(RULE_BLIND_CONDITIONS, values): _select(
                        BLIND_CONDITIONS, "blind_condition", multiple=True
                    ),
                    _opt(RULE_MODES, values): _select(MODES, "mode", multiple=True),
                    _opt(RULE_CONDITIONS, values): CONDITIONS,
                }
            )
        ),
        vol.Required("then_section"): section(
            vol.Schema(
                {_dflt(RULE_TARGET, values, "hold"): _select(RULE_TARGETS, "target")}
            )
        ),
    }
    action = dict(values.get("shade_action") or {})
    fields[vol.Optional("shade_action_section")] = section(
        vol.Schema(
            {
                vol.Optional(CONF_OWN_SHADE_ACTION, default=bool(action)): BOOL,
                **_shade_action_fields(action),
            }
        ),
        {"collapsed": not action},
    )
    timing = (
        RULE_BLIND_DELAYS,
        RULE_WAIT,
        RULE_WAIT_WHILE,
        RULE_KEEP,
        RULE_KEEP_WHILE,
        RULE_KEEP_UNTIL_RAISED,
    )
    fields[vol.Required("timing_section")] = section(
        vol.Schema(
            {
                _dflt(RULE_BLIND_DELAYS, values, False): BOOL,
                _opt(RULE_WAIT, values): MINUTES,
                _opt(RULE_WAIT_WHILE, values): CONDITIONS,
                _opt(RULE_KEEP, values): MINUTES,
                _opt(RULE_KEEP_WHILE, values): CONDITIONS,
                _dflt(RULE_KEEP_UNTIL_RAISED, values, False): BOOL,
            }
        ),
        {"collapsed": not any(values.get(key) for key in timing)},
    )
    if new if place is None else place:
        options = _place_options(rules, texts)
        index = insert_index(rules, values.get(RULE_AFTER))
        default = rules[index - 1][RULE_ID] if index > 0 else TOP
        fields[vol.Required("place_section")] = section(
            vol.Schema({vol.Optional(RULE_AFTER, default=default): _labelled(options)})
        )
    return vol.Schema(fields)


async def _rule_from_input(
    hass: HomeAssistant, user_input: Mapping[str, Any], base: Mapping[str, Any]
) -> dict[str, Any]:
    """A user row from the rule form (raises vol.Invalid)."""
    rule: dict[str, Any] = {
        RULE_ID: base.get(RULE_ID) or new_rule_id(),
        RULE_NAME: user_input.get(RULE_NAME, ""),
        RULE_BLIND_CONDITIONS: validate_blind_conditions(
            list(user_input.get(RULE_BLIND_CONDITIONS) or [])
        ),
        RULE_CONDITIONS: await _validate_conditions(
            hass, user_input.get(RULE_CONDITIONS)
        ),
        RULE_TARGET: user_input.get(RULE_TARGET, "hold"),
    }
    if user_input.get(RULE_MODES):
        rule[RULE_MODES] = [m for m in MODES if m in user_input[RULE_MODES]]
    for key in (RULE_WAIT, RULE_KEEP):
        if user_input.get(key):
            rule[key] = float(user_input[key])
    for key in (RULE_WAIT_WHILE, RULE_KEEP_WHILE):
        if user_input.get(key):
            rule[key] = await _validate_conditions(hass, user_input[key])
    if user_input.get(RULE_KEEP_UNTIL_RAISED):
        rule[RULE_KEEP_UNTIL_RAISED] = True
    if user_input.get(RULE_BLIND_DELAYS):
        rule[RULE_BLIND_DELAYS] = True
    action = dict(user_input.get("shade_action_section") or {})
    if action.pop(CONF_OWN_SHADE_ACTION, False):
        if not action.get(CONF_IGNORE_AWNING):
            action.pop(CONF_IGNORE_AWNING, None)
        rule["shade_action"] = SHADE_ACTION_SCHEMA(action)
    return rule


# --- config flow -----------------------------------------------------------


class ShadeControlConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the controller, optionally with a first set of blinds."""

    VERSION = 1
    # 2: the shade action's default is close (was favourite)
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Start empty."""
        self._options: dict[str, Any] = {}
        self._covers: list[str] = []

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ShadeControlOptionsFlow:
        """The controller's settings and rule list."""
        return ShadeControlOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Blinds are subentries."""
        return {SUBENTRY_BLIND: BlindSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The shading season, wind sensors, and which covers to add."""
        if user_input is not None:
            user_input = _flat(user_input)
            self._covers = list(user_input.pop(CONF_COVERS, []) or [])
            self._options = {
                k: v for k, v in user_input.items() if v not in (None, "", [])
            }
            if self._covers:
                return await self.async_step_confirm_blinds()
            return self._create([])
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_COVERS): COVERS,
                    vol.Required("season_section"): section(
                        vol.Schema(
                            {
                                vol.Optional(CONF_SEASON_SENSOR): SEASON_INPUT,
                                vol.Optional(
                                    CONF_SEASON_THRESHOLD, default=16.0
                                ): _number(-30, 50, 0.5, "°C"),
                            }
                        )
                    ),
                    vol.Required("protection_section"): section(
                        vol.Schema(
                            {
                                vol.Optional(CONF_WIND_SENSORS): BINARIES,
                                vol.Optional(CONF_RAIN_SENSORS): BINARIES,
                            }
                        )
                    ),
                    vol.Required("occupancy_section"): section(
                        vol.Schema({vol.Optional(CONF_OCCUPANCY_SENSORS): BINARIES})
                    ),
                }
            ),
        )

    async def async_step_confirm_blinds(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show what was matched for each cover."""
        if user_input is not None:
            use = user_input.get(CONF_USE_SUGGESTIONS, True)
            hide = bool(user_input.get(CONF_HIDE_ORIGINAL))
            return self._create(
                _new_subentries(self.hass, self._covers, use, set(), hide)
            )
        return self.async_show_form(
            step_id="confirm_blinds",
            data_schema=CONFIRM_BLINDS_SCHEMA,
            description_placeholders={
                "matches": _matches_table(self.hass, self._covers)
            },
        )

    def _create(self, subentries: list[dict[str, Any]]) -> ConfigFlowResult:
        return self.async_create_entry(
            title=TITLE, data={}, options=self._options, subentries=subentries
        )


# --- options flow ----------------------------------------------------------


# The test form's texts (selector.test_text in translations/; English
# fallback)
TEST_TEXTS = {
    "live": (
        "**Current sensor values:** sun sensor {sun}, window open {window}, "
        "shading season {season}{ignore}, hot season {hot}, wind protection "
        "{wind}, rain protection {rain}{no_rain}, occupied {occupied}, master "
        "switch {master}, override {override}, mode {mode}."
    ),
    "ignore": "(this blind ignores the shading season)",
    "no_rain": "(not for this blind)",
    "numbers": "Profile angle {profile_angle}, open limit {open_limit}.",
    "lowest": "Lowest position {position} %: {state}.",
    "highest": "Highest position {position} %: {state}.",
    "on": "on",
    "off": "off",
    "unknown": "unknown",
    "none": "–",
    "start": "Set the inputs you want to change, then submit.",
    "current": "**With the current values:** {target} by {rule}.",
    "simulated": "**Simulated, nothing sent:** {target} by {rule}.",
    "executed": (
        "**Executed on the blind** (the test ends at {until} at the latest): "
        "{target} by {rule}."
    ),
    "command": "Command: {command}",
    "command_held": "Command: {command}, not sent now ({reason})",
    "no_command": "No command ({reason})",
}


async def _test_texts(hass: HomeAssistant) -> tuple[dict[str, str], str]:
    texts = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    return texts, f"component.{DOMAIN}.selector"


def _test_schema(
    blind: Any, values: Mapping[str, Any], texts: LabelTexts | None = None
) -> vol.Schema:
    """The test form, prefilled with the last answers."""
    inputs = values.get(SECTION_INPUTS) or {}
    rows = values.get(SECTION_ROWS) or {}
    input_fields: dict[Any, Any] = {
        vol.Required(key, default=inputs.get(key, LIVE)): _select(
            [LIVE, ON, OFF, UNKNOWN], "test_value"
        )
        for key in UNKNOWN_INPUTS
    }
    for key in SWITCH_INPUTS:
        input_fields[vol.Required(key, default=inputs.get(key, LIVE))] = _select(
            [LIVE, ON, OFF], "test_value"
        )
    input_fields[vol.Required(IN_MODE, default=inputs.get(IN_MODE, LIVE))] = _select(
        [LIVE, *MODES], "test_mode"
    )
    # Every blind, with or without the sensors (awnings use neither)
    if blind.kind != KIND_AWNING:
        input_fields[_opt(IN_PROFILE_ANGLE, inputs)] = _number(-90, 90, 0.1, "°")
        input_fields[_opt(IN_OPEN_LIMIT, inputs)] = _number(0, 100, 1, "%")
    labels = [(r[RULE_ID], _rule_label(i, r, texts)) for i, r in enumerate(blind.rules)]
    return vol.Schema(
        {
            vol.Required(F_EXECUTE, default=bool(values.get(F_EXECUTE))): BOOL,
            vol.Required(F_SKIP_DELAYS, default=bool(values.get(F_SKIP_DELAYS))): BOOL,
            vol.Required(F_END, default=False): BOOL,
            vol.Required(SECTION_INPUTS): section(vol.Schema(input_fields)),
            vol.Required(SECTION_ROWS): section(
                vol.Schema(
                    {
                        _opt(F_ROWS_ON, rows): _labelled(labels, multiple=True),
                        _opt(F_ROWS_OFF, rows): _labelled(labels, multiple=True),
                    }
                ),
                {"collapsed": not (rows.get(F_ROWS_ON) or rows.get(F_ROWS_OFF))},
            ),
        }
    )


async def _test_live(hass: HomeAssistant, blind: Any) -> str:
    """The blind's real inputs now, in one paragraph."""
    texts, prefix = await _test_texts(hass)

    def text(key: str) -> str:
        return texts.get(f"{prefix}.test_text.options.{key}", TEST_TEXTS[key])

    def onoff(value: bool | None) -> str:
        return text(UNKNOWN if value is None else ON if value else OFF)

    def number(value: float | None) -> str:
        return text("none") if value is None else f"{value:g}"

    real = blind.live_inputs()
    mode = texts.get(f"{prefix}.mode.options.{real[IN_MODE]}", real[IN_MODE])
    live = text("live").format(
        sun=onoff(real[IN_SUN]),
        window=onoff(real[IN_WINDOW]),
        season=onoff(real["season"]),
        ignore=" " + text("ignore") if blind.settings.get(CONF_IGNORE_SEASON) else "",
        hot=onoff(real["hot"]),
        wind=onoff(real["wind"]),
        rain=onoff(real[IN_RAIN]),
        no_rain="" if blind.rain_protect else " " + text("no_rain"),
        occupied=onoff(real[IN_OCCUPIED]),
        master=onoff(real["master"]),
        override=onoff(real["override"]),
        mode=mode,
    )
    for name, key, input_key in (
        ("lowest", CONF_LOWEST_POSITION, IN_LOWEST_WHILE),
        ("highest", CONF_HIGHEST_POSITION, IN_HIGHEST_WHILE),
    ):
        value = blind.settings.get(key)
        if value not in (None, "") and blind.kind != KIND_AWNING:
            live += " " + text(name).format(
                position=f"{float(value):g}",
                state=onoff(real[input_key] is not False),
            )
    profile = blind.settings.get(CONF_PROFILE_SENSOR)
    limit = blind.settings.get(CONF_OPEN_LIMIT_SENSOR)
    if profile or limit:
        live += " " + text("numbers").format(
            profile_angle=number(state_float(hass.states.get(profile or ""))),
            open_limit=number(state_float(hass.states.get(limit or ""))),
        )
    return live


async def _test_result(
    hass: HomeAssistant, result: TestResult, executed: bool, current: bool = False
) -> str:
    """The test's result: target, winning row, command, and every row.
    current: no test yet, the rows with the current values."""
    texts, prefix = await _test_texts(hass)

    def text(key: str) -> str:
        return texts.get(f"{prefix}.test_text.options.{key}", TEST_TEXTS[key])

    decision = result.decision
    if decision.rule is not None and decision.index is not None:
        name = decision.rule.get(RULE_NAME) or decision.rule[RULE_ID]
        rule = texts.get(
            f"{prefix}.preview.options.rule", PREVIEW_TEXTS["rule"]
        ).format(number=decision.index + 1, name=name)
    else:
        rule = texts.get(f"{prefix}.preview.options.no_rule", PREVIEW_TEXTS["no_rule"])
    target = texts.get(f"{prefix}.target.options.{result.target}", result.target)
    if decision.simulation is not None:
        target = texts.get(
            f"{prefix}.preview.options.simulation", PREVIEW_TEXTS["simulation"]
        ).format(target=target)
    if executed:
        until = (
            dt_util.as_local(result.until).strftime("%H:%M") if result.until else "–"
        )
        head = text("executed").format(target=target, rule=rule, until=until)
    elif current:
        head = text("current").format(target=target, rule=rule)
    else:
        head = text("simulated").format(target=target, rule=rule)
    if result.command is None:
        command = text("no_command").format(reason=result.reason)
    elif result.sent:
        command = text("command").format(command=result.command)
    else:
        command = text("command_held").format(
            command=result.command, reason=result.reason
        )
    rows = "\n".join(result.trace)
    start = f"{text('start')}\n\n" if current else ""
    return f"{start}{head}\n\n{command}\n\n{rows}"


class ShadeControlOptionsFlow(OptionsFlow):
    """The controller's settings, rule list, and adding blinds."""

    def __init__(self) -> None:
        """Edits collect in _options until Save."""
        self._options: dict[str, Any] | None = None
        self._rule_id: str | None = None
        self._draft: dict[str, Any] = {}
        self._covers: list[str] = []
        self._test_blind: str | None = None
        self._test_values: dict[str, Any] = {}
        self._test_result: TestResult | None = None

    @property
    def options(self) -> dict[str, Any]:
        """The options being edited."""
        if self._options is None:
            self._options = copy.deepcopy(dict(self.config_entry.options))
            self._options[CONF_RULES] = complete(self._options.get(CONF_RULES))
        return self._options

    @property
    def rules(self) -> list[dict[str, Any]]:
        """The rule list being edited."""
        return self.options[CONF_RULES]

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The main menu, or the rules if a card asked for them."""
        _ = self.options
        if take_edit_rules(self.hass, self.config_entry.entry_id):
            return await self.async_step_rules()
        menu = ["settings", "shade_action", "override", "rules"]
        return self.async_show_menu(
            step_id="init", menu_options=[*menu, "add_blinds", "test", "save"]
        )

    # test mode

    def _blinds(self) -> dict[str, Any]:
        controller = getattr(self.config_entry, "runtime_data", None)
        return getattr(controller, "blinds", None) or {}

    async def async_step_test(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Test a blind: which one."""
        blinds = self._blinds()
        if not blinds:
            return self.async_abort(reason="no_blinds")
        if user_input is not None:
            self._end_test()
            self._test_blind = user_input["blind"]
            self._test_values, self._test_result = {}, None
            return await self.async_step_test_inputs()
        return self.async_show_form(
            step_id="test",
            data_schema=vol.Schema(
                {
                    vol.Required("blind"): _labelled(
                        [(i, b.name) for i, b in blinds.items()]
                    )
                }
            ),
        )

    async def async_step_test_inputs(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Test a blind: the inputs, and what the blind does with them."""
        blind = self._blinds().get(self._test_blind or "")
        if blind is None:
            return await self.async_step_init()
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get(F_END):
                self._end_test()
                return await self.async_step_init()
            try:
                test = from_form(user_input)
            except ValueError:
                errors["base"] = "test_rows_both"
            else:
                self._test_values = user_input
                if test.execute:
                    self._test_result = blind.start_test(test)
                else:
                    blind.stop_test()
                    self._test_result = blind.simulate(test)
        executed = blind.test is not None
        result, current = self._test_result, self._test_result is None
        if result is None:
            # Nothing tested yet: what the rows give with the current values
            result = blind.simulate(TestInputs())
        return self.async_show_form(
            step_id="test_inputs",
            data_schema=_test_schema(
                blind, self._test_values, await _label_texts(self.hass)
            ),
            errors=errors,
            description_placeholders={
                "blind": blind.name,
                "live": await _test_live(self.hass, blind),
                "result": await _test_result(self.hass, result, executed, current),
            },
        )

    def _end_test(self) -> None:
        blind = self._blinds().get(self._test_blind or "")
        if blind is not None:
            blind.stop_test()
        self._test_blind = None

    @callback
    def async_remove(self) -> None:
        """The dialog closed: end an executed test."""
        self._end_test()

    async def async_step_save(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Store everything (the entry reloads)."""
        return self.async_create_entry(data=self.options)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Shading and hot season, wind, rain, delays, gap between
        commands."""
        if user_input is not None:
            # group_covers: an option that was removed
            for key in (
                CONF_SEASON_SENSOR,
                CONF_HOT_SENSOR,
                CONF_WIND_SENSORS,
                CONF_RAIN_SENSORS,
                CONF_OCCUPANCY_SENSORS,
                "group_covers",
            ):
                self.options.pop(key, None)
            self.options.update(
                {k: v for k, v in _flat(user_input).items() if v not in (None, "")}
            )
            return await self.async_step_init()
        values = controller_options(self.options)
        return self.async_show_form(
            step_id="settings", data_schema=_settings_schema(values)
        )

    async def async_step_shade_action(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The default shade action of blinds and awnings: the choice."""
        values = controller_options(self.options)
        if user_input is not None:
            _apply_choices(user_input, values)
            self._store(values, SHADE_ACTION_DEFAULTS)
            return await self.async_step_shade_action_values()
        return self.async_show_form(
            step_id="shade_action",
            data_schema=vol.Schema(
                {
                    **_shade_choice_field(values),
                    _req(CONF_AWNING_ACTION, values, ACTION_OPEN): _select(
                        AWNING_ACTIONS, "awning_action"
                    ),
                }
            ),
        )

    async def async_step_shade_action_values(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The positions the chosen shade actions need (skipped if none)."""
        values = controller_options(self.options)
        errors: dict[str, str] = {}
        error = ""
        if user_input is not None:
            try:
                self.options.update(_shading_input(user_input))
            except vol.Invalid as err:
                errors["base"] = "invalid_calibration"
                error = str(err)
            else:
                return await self.async_step_init()
        fields = _position_fields(values, blinds=True, awnings=True)
        # Collapsed unless the default shade action uses them: blinds can
        # choose them for themselves
        for name, uses, shown in (
            (
                SECTION_BLOCK_SUN,
                _tilts(values) and values.get(CONF_TILT_MODE) == TILT_BLOCK_SUN,
                _block_sun_fields(values),
            ),
            (
                SECTION_OPEN_LIMIT,
                _lifts(values) and values.get(CONF_LIFT_MODE) == LIFT_OPEN_LIMIT,
                _open_limit_fields(values),
            ),
        ):
            fields[vol.Required(name)] = section(
                vol.Schema(shown), {"collapsed": not uses}
            )
        return self.async_show_form(
            step_id="shade_action_values",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"error": error},
        )

    async def async_step_override(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manual override: off, or when it ends."""
        values = controller_options(self.options)
        if user_input is not None:
            _apply_choices(user_input, values)
            self._store(values, OVERRIDE_DEFAULTS)
            return await self.async_step_override_values()
        return self.async_show_form(
            step_id="override", data_schema=vol.Schema(_override_choice_field(values))
        )

    async def async_step_override_values(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """What the chosen override needs (skipped when off)."""
        fields = _override_value_fields(controller_options(self.options))
        if user_input is not None or not fields:
            self.options.update(user_input or {})
            return await self.async_step_init()
        return self.async_show_form(
            step_id="override_values", data_schema=vol.Schema(fields)
        )

    def _store(self, values: Mapping[str, Any], keys: Mapping[str, Any]) -> None:
        """Take these keys from merged settings into the options."""
        self.options.update({k: values[k] for k in keys if k in values})

    # rules

    async def async_step_rules(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The rule menu."""
        return self.async_show_menu(
            step_id="rules",
            menu_options=[
                "rule_add",
                "rule_recipe",
                "rule_pick_edit",
                "rule_move",
                "rule_delete",
                "rule_yaml",
                "rule_defaults",
                "init",
            ],
        )

    async def _rule_options(self) -> list[tuple[str, str]]:
        texts = await _label_texts(self.hass)
        return [
            (r[RULE_ID], _rule_label(i, r, texts)) for i, r in enumerate(self.rules)
        ]

    async def _placeholders(self) -> dict[str, str]:
        return {
            "rules": _rules_text(self.rules, await _label_texts(self.hass)),
            "preview": await _preview(self.hass, self.config_entry, self.rules),
        }

    async def async_step_rule_add(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add an empty row."""
        self._rule_id, self._draft = None, {}
        return await self.async_step_rule_form()

    async def async_step_rule_recipe(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a row from a recipe, then adapt it."""
        if user_input is not None:
            recipe = user_input[CONF_RECIPE]
            if recipe == BACK:
                return await self.async_step_rules()
            texts = await translation.async_get_translations(
                self.hass, self.hass.config.language, "selector", [DOMAIN]
            )
            prefix = f"component.{DOMAIN}.selector"
            self._rule_id, self._draft = (
                None,
                recipe_row(
                    recipe,
                    texts.get(f"{prefix}.recipe_name.options.{recipe}"),
                    texts.get(f"{prefix}.recipe_example.options.calendar_event"),
                    self.rules,
                ),
            )
            return await self.async_step_rule_form()
        return self.async_show_form(
            step_id="rule_recipe",
            data_schema=vol.Schema(
                {vol.Required(CONF_RECIPE): _select([*RECIPES, BACK], "recipe")}
            ),
        )

    async def async_step_rule_pick_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a row to edit."""
        if user_input is not None:
            if user_input[CONF_RULE] == BACK:
                return await self.async_step_rules()
            self._rule_id = user_input[CONF_RULE]
            self._draft = next(r for r in self.rules if r[RULE_ID] == self._rule_id)
            return await self.async_step_rule_form()
        return self.async_show_form(
            step_id="rule_pick_edit",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_RULE): await _with_back(
                        self.hass, await self._rule_options()
                    )
                }
            ),
            description_placeholders=await self._placeholders(),
        )

    async def async_step_rule_form(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit one row: when (blind conditions and conditions) → target, timing."""
        errors: dict[str, str] = {}
        error = ""
        new = self._rule_id is None
        if user_input is not None and user_input.get(CONF_GO_BACK):
            return await self.async_step_rules()
        if user_input is not None:
            user_input = _flat(user_input, keep="shade_action_section")
            if user_input.get(RULE_AFTER) == TOP:
                user_input[RULE_AFTER] = ""
            try:
                rule = await _rule_from_input(self.hass, user_input, self._draft)
            except vol.Invalid as err:
                errors["base"] = "invalid_rule"
                error = str(err)
                self._draft = {**self._draft, **user_input}
            else:
                if new:
                    after = user_input.get(RULE_AFTER)
                    self.rules.insert(insert_index(self.rules, after), rule)
                else:
                    index = next(
                        i
                        for i, r in enumerate(self.rules)
                        if r[RULE_ID] == self._rule_id
                    )
                    self.rules[index] = rule
                return await self.async_step_rules()
        return self.async_show_form(
            step_id="rule_form",
            data_schema=_rule_schema(
                self._draft,
                self.rules,
                new=new,
                texts=await _label_texts(self.hass),
            ),
            errors=errors,
            description_placeholders={**await self._placeholders(), "error": error},
        )

    async def async_step_rule_move(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Move a row to another place in the list."""
        if user_input is not None and user_input[CONF_RULE] == BACK:
            return await self.async_step_rules()
        if user_input is not None:
            self.options[CONF_RULES] = move_to(
                self.rules, user_input[CONF_RULE], _place(user_input.get(CONF_TO))
            )
            return await self.async_step_rules()
        return self.async_show_form(
            step_id="rule_move",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_RULE): await _with_back(
                        self.hass, await self._rule_options()
                    ),
                    vol.Required(CONF_TO): _labelled(
                        _place_options(self.rules, await _label_texts(self.hass))
                    ),
                }
            ),
            description_placeholders=await self._placeholders(),
        )

    async def async_step_rule_delete(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Delete a row."""
        if user_input is not None and user_input[CONF_RULE] == BACK:
            return await self.async_step_rules()
        if user_input is not None:
            self.options[CONF_RULES] = [
                r for r in self.rules if r[RULE_ID] != user_input[CONF_RULE]
            ]
            return await self.async_step_rules()
        return self.async_show_form(
            step_id="rule_delete",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_RULE): await _with_back(
                        self.hass, await self._rule_options()
                    )
                }
            ),
            description_placeholders=await self._placeholders(),
        )

    async def async_step_rule_defaults(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Replace the whole list with this release's defaults, once confirmed."""
        if user_input is not None:
            if user_input[CONF_RESET] == CONF_RESET:
                self.options[CONF_RULES] = default_rules()
            return await self.async_step_rules()
        texts = await _label_texts(self.hass)
        return self.async_show_form(
            step_id="rule_defaults",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_RESET, default=BACK): _select(
                        [BACK, CONF_RESET], "reset_defaults"
                    )
                }
            ),
            description_placeholders={
                "rules": _rules_text(self.rules, texts),
                "defaults": _rules_text(default_rules(), texts),
            },
        )

    async def async_step_rule_yaml(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the whole list as YAML."""
        errors: dict[str, str] = {}
        error = ""
        if user_input is not None and user_input.get(CONF_GO_BACK):
            return await self.async_step_rules()
        if user_input is not None:
            try:
                rules = await validate_rules(self.hass, user_input.get(CONF_YAML) or [])
            except vol.Invalid as err:
                errors[CONF_YAML] = "invalid_rule"
                error = str(err)
            else:
                self.options[CONF_RULES] = complete(rules)
                return await self.async_step_rules()
        return self.async_show_form(
            step_id="rule_yaml",
            data_schema=vol.Schema(
                {
                    **GO_BACK_FIELD,
                    vol.Optional(CONF_YAML, default=copy.deepcopy(self.rules)): YAML,
                }
            ),
            errors=errors,
            description_placeholders={"error": error},
        )

    # add blinds

    async def async_step_add_blinds(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick covers to add as blinds."""
        if user_input is not None:
            taken = _covers_taken(self.config_entry)
            self._covers = [
                c for c in user_input.get(CONF_COVERS, []) if c not in taken
            ]
            if not self._covers:
                return await self.async_step_init()
            return await self.async_step_confirm_blinds()
        return self.async_show_form(
            step_id="add_blinds",
            data_schema=vol.Schema({vol.Required(CONF_COVERS): COVERS}),
        )

    async def async_step_confirm_blinds(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the matches, then add the blinds and save."""
        if user_input is not None:
            use = user_input.get(CONF_USE_SUGGESTIONS, True)
            taken = _covers_taken(self.config_entry)
            hide = bool(user_input.get(CONF_HIDE_ORIGINAL))
            for sub in _new_subentries(self.hass, self._covers, use, taken, hide):
                self.hass.config_entries.async_add_subentry(
                    self.config_entry,
                    ConfigSubentry(
                        data=sub["data"],
                        subentry_type=sub["subentry_type"],
                        title=sub["title"],
                        unique_id=sub["unique_id"],
                    ),
                )
            return self.async_create_entry(data=self.options)
        return self.async_show_form(
            step_id="confirm_blinds",
            data_schema=CONFIRM_BLINDS_SCHEMA,
            description_placeholders={
                "matches": _matches_table(self.hass, self._covers)
            },
        )


def _covers_taken(entry: ConfigEntry) -> set[str]:
    return {
        s.data.get(CONF_COVER)
        for s in entry.subentries.values()
        if s.subentry_type == SUBENTRY_BLIND
    }


# --- blind subentry flow ---------------------------------------------------

SECTION_BLOCK_SUN = "block_sun"
SECTION_OPEN_LIMIT = "open_limit"
SECTION_OVERRIDE = "override"
SECTION_AWNING = "awning_section"
# Awnings (docs/awnings.md): an awning's own settings, and a blind's
# behind an awning. Per blind only; empty removes them.
AWNING_KEYS = (
    CONF_EXTENSION_SENSOR,
    CONF_FURTHEST_OUT,
    CONF_LEAST_OUT,
    CONF_VALANCE_COVER,
    CONF_VALANCE_SENSOR,
    CONF_DRY_AFTER_RAIN,
)
BEHIND_AWNING_KEYS = (CONF_OPEN_LIMIT_AWNING_SENSOR, CONF_SHADED_BY)
BLIND_KEYS = (
    CONF_COVER,
    CONF_KIND,
    CONF_HIDE_ORIGINAL,
    CONF_SUN_SENSOR,
    CONF_SHADE_DELAY_ENABLE,
    CONF_OPEN_DELAY_ENABLE,
    CONF_IGNORE_SEASON,
    CONF_EXTRA_WIND_SENSORS,
    CONF_RAIN_PROTECT,
    CONF_WINDOW_SENSORS,
    CONF_OCCUPANCY_SENSORS,
    CONF_TILT_STEPS,
    CONF_TILT_REHOME,
    CONF_LOWEST_POSITION,
    CONF_LOWEST_WHILE,
    CONF_HIGHEST_POSITION,
    CONF_HIGHEST_WHILE,
    CONF_HIGHEST_PROTECT,
)
LIMIT_KEYS = BLIND_KEYS[-5:]
SLAT_KEYS = (CONF_TILT_STEPS, CONF_TILT_REHOME)
# The sensors of block the sun and the open limit: per blind only, empty
# removes them
BLIND_OPTIONAL_KEYS = (
    CONF_PROFILE_SENSOR,
    CONF_OPEN_LIMIT_SENSOR,
    *BEHIND_AWNING_KEYS,
    *AWNING_KEYS,
)
RULE_KEYS = (CONF_RULES_REMOVED, CONF_RULES_ADDED, CONF_RULES_CHANGED)


def _calibration_text(points: Any) -> str:
    try:
        return ", ".join(f"{a:g}:{t:g}" for a, t in points)
    except (TypeError, ValueError):
        return _calibration_text(BLOCK_SUN_DEFAULTS[CONF_TILT_CALIBRATION])


def _parse_calibration_text(text: str) -> list[list[float]]:
    """ "0:100, 75:0" -> [[0, 100], [75, 0]] (raises vol.Invalid)."""
    points = []
    for part in re.split(r"[,;\s]+", text.strip()):
        if not part:
            continue
        try:
            angle, tilt = part.split(":")
            points.append([float(angle), float(tilt)])
        except ValueError as err:
            raise vol.Invalid(f"'{part}' isn't angle:tilt") from err
    if len(points) < 2:
        raise vol.Invalid("at least two points are needed")
    return sorted(points)


def _calibration_marker(
    values: Mapping[str, Any], own: Mapping[str, Any] | None
) -> vol.Marker:
    """The tilt calibration as text: required for the controller, for a
    blind optional with only its own value (empty follows the controller)."""
    if own is None:
        return vol.Required(
            CONF_TILT_CALIBRATION,
            default=_calibration_text(values.get(CONF_TILT_CALIBRATION)),
        )
    if own.get(CONF_TILT_CALIBRATION) is None:
        return vol.Optional(CONF_TILT_CALIBRATION)
    return vol.Optional(
        CONF_TILT_CALIBRATION,
        description={"suggested_value": _calibration_text(own[CONF_TILT_CALIBRATION])},
    )


def _block_sun_fields(
    values: Mapping[str, Any], own: Mapping[str, Any] | None = None
) -> dict[vol.Marker, Any]:
    """Tilt that blocks the sun; for a blind (own given) with its sensor."""
    sensor = {} if own is None else {_opt(CONF_PROFILE_SENSOR, values): NUMERIC}
    d = BLOCK_SUN_DEFAULTS
    return {
        **sensor,
        _value_marker(CONF_SLAT_WIDTH, values, d[CONF_SLAT_WIDTH], own): _number(
            1, 500, 1, "mm"
        ),
        _value_marker(CONF_SLAT_SPACING, values, d[CONF_SLAT_SPACING], own): _number(
            1, 500, 1, "mm"
        ),
        _calibration_marker(values, own): TEXT,
        _value_marker(CONF_TILT_MARGIN, values, d[CONF_TILT_MARGIN], own): _number(
            0, 45, 0.5, "°"
        ),
        _value_marker(CONF_MIN_ANGLE, values, d[CONF_MIN_ANGLE], own): _number(
            -90, 90, 1, "°"
        ),
        _value_marker(CONF_RETILT_CHANGE, values, d[CONF_RETILT_CHANGE], own): PERCENT,
        _value_marker(
            CONF_RETILT_INTERVAL, values, d[CONF_RETILT_INTERVAL], own
        ): MINUTES,
    }


def _open_limit_fields(
    values: Mapping[str, Any],
    own: Mapping[str, Any] | None = None,
    behind_awning: bool = False,
) -> dict[vol.Marker, Any]:
    """Lift that follows the open limit; for a blind (own given) with its
    sensor, and behind an awning (behind_awning) the open limit with the
    awning and the awnings in front."""
    sensor = {} if own is None else {_opt(CONF_OPEN_LIMIT_SENSOR, values): NUMERIC}
    if own is not None and behind_awning:
        sensor[_opt(CONF_OPEN_LIMIT_AWNING_SENSOR, values)] = NUMERIC
        sensor[_opt(CONF_SHADED_BY, values)] = COVERS
    d = OPEN_LIMIT_DEFAULTS
    return {
        **sensor,
        _value_marker(
            CONF_POSITION_GLASS_TOP, values, d[CONF_POSITION_GLASS_TOP], own
        ): PERCENT,
        _value_marker(
            CONF_POSITION_GLASS_BOTTOM, values, d[CONF_POSITION_GLASS_BOTTOM], own
        ): PERCENT,
        _value_marker(CONF_LIFT_CHANGE, values, d[CONF_LIFT_CHANGE], own): PERCENT,
        _value_marker(CONF_LIFT_INTERVAL, values, d[CONF_LIFT_INTERVAL], own): MINUTES,
    }


def _awning_fields(
    values: Mapping[str, Any], own: Mapping[str, Any] | None
) -> dict[vol.Marker, Any]:
    """An awning's own settings: what it follows, its limits, a motorised
    valance, drying after rain."""
    d = OPEN_LIMIT_DEFAULTS
    return {
        _opt(CONF_EXTENSION_SENSOR, values): NUMERIC,
        _value_marker(CONF_LIFT_CHANGE, values, d[CONF_LIFT_CHANGE], own): PERCENT,
        _value_marker(CONF_LIFT_INTERVAL, values, d[CONF_LIFT_INTERVAL], own): MINUTES,
        _opt(CONF_FURTHEST_OUT, values): _number(1, 100, 1, "%"),
        _opt(CONF_LEAST_OUT, values): _number(1, 100, 1, "%"),
        _opt(CONF_VALANCE_COVER, values): COVER,
        _opt(CONF_VALANCE_SENSOR, values): NUMERIC,
        _opt(CONF_DRY_AFTER_RAIN, values): _number(1, 240, 1, "min"),
    }


def _behind_awning(values: Mapping[str, Any]) -> bool:
    """Whether a blind's form offers the awning fields: it has them, or
    sun_exposure says its window is under an awning (the suggestions
    filled in by _with_awning_suggestions)."""
    return any(values.get(k) for k in BEHIND_AWNING_KEYS)


# What an edit fills in from sun_exposure while none of the group is set
AWNING_SUGGESTED = (CONF_EXTENSION_SENSOR, CONF_VALANCE_COVER, CONF_VALANCE_SENSOR)


def _with_awning_suggestions(
    hass: HomeAssistant, values: dict[str, Any]
) -> dict[str, Any]:
    """A stored blind's values for its edit form, with sun_exposure's
    awning suggestions where it has none of them yet: an awning's extension
    and valance, a blind's open limit with awning and *Shaded by*. So a
    blind added before its awning was described gets them by being edited."""
    keys = (
        AWNING_SUGGESTED if values.get(CONF_KIND) == KIND_AWNING else BEHIND_AWNING_KEYS
    )
    if any(values.get(k) for k in keys) or not values.get(CONF_COVER):
        return values
    found = suggest(hass, values[CONF_COVER])
    return {**values, **{k: found[k] for k in keys if found.get(k)}}


def _shading_input(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """A form's input with the sections flattened and the tilt calibration
    parsed (raises vol.Invalid). An empty calibration is None."""
    flat = _flat(user_input)
    if CONF_TILT_CALIBRATION in flat:
        text = str(flat[CONF_TILT_CALIBRATION] or "").strip()
        flat[CONF_TILT_CALIBRATION] = _parse_calibration_text(text) if text else None
    return flat


class BlindSubentryFlow(ConfigSubentryFlow):
    """Add or edit a blind (or awning) in three steps: the basics, the
    shade action and override choices, then only the values those need."""

    def __init__(self) -> None:
        """Start empty."""
        self._cover: str | None = None
        self._subentry: ConfigSubentry | None = None
        self._basics: dict[str, Any] = {}  # BLIND_KEYS and rule differences
        self._own: dict[str, Any] = {}  # overridable settings set for this blind
        self._diffs: dict[str, Any] = {}  # rule differences (RULE_KEYS)
        self._stale: list[tuple[str, dict[str, str]]] = []  # dropped differences
        self._rule_id: str | None = None  # the row being edited (None: new)
        self._draft: dict[str, Any] = {}
        self._values: dict[str, Any] = {}  # per-blind settings

    @property
    def _controller(self) -> dict[str, Any]:
        return controller_options(self._get_entry().options)

    @property
    def _is_awning(self) -> bool:
        return self._basics.get(CONF_KIND) == KIND_AWNING

    @property
    def _merged(self) -> dict[str, Any]:
        """The blind's settings as they'd apply: its own, else the controller's."""
        return blind_settings(self._controller, {**self._values, **self._own})

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick the cover."""
        errors: dict[str, str] = {}
        if user_input is not None:
            cover = user_input[CONF_COVER]
            if cover in _covers_taken(self._get_entry()):
                errors[CONF_COVER] = "already_configured"
            elif check_ids(self.hass, self._get_entry(), None, cover, False) == (
                ERROR_OWN_COVER
            ):
                errors[CONF_COVER] = ERROR_OWN_COVER
            else:
                self._cover = cover
                return await self.async_step_details()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_COVER): COVER}),
            errors=errors,
        )

    async def async_step_details(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """The basics of a new blind, prefilled with suggestions."""
        assert self._cover is not None
        values = {
            CONF_COVER: self._cover,
            # A choice: it renames another integration's entity
            CONF_HIDE_ORIGINAL: False,
            **suggest(self.hass, self._cover),
        }
        return await self._basics_form("details", None, values, user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Edit a blind: the basics, or the rules if a card asked for them
        (everything else as stored)."""
        subentry = self._get_reconfigure_subentry()
        if user_input is None and take_edit_rules(self.hass, subentry.subentry_id):
            values = dict(subentry.data)
            self._take_basics(subentry, values, values)
            return await self.async_step_rules()
        return await self._basics_form(
            "reconfigure",
            subentry,
            _with_awning_suggestions(self.hass, dict(subentry.data)),
            user_input,
        )

    async def _basics_form(
        self,
        step_id: str,
        subentry: ConfigSubentry | None,
        values: dict[str, Any],
        user_input: dict[str, Any] | None,
    ) -> SubentryFlowResult:
        entry = self._get_entry()
        controller = self._controller
        own = {k: values[k] for k in OVERRIDABLE_DEFAULTS if values.get(k) is not None}
        errors: dict[str, str] = {}
        error = ""
        if user_input is not None:
            user_input = _flat(user_input)
            taken = _covers_taken(entry)
            if subentry is not None:
                taken -= {subentry.data.get(CONF_COVER)}
            if user_input.get(CONF_KIND) == KIND_AWNING:
                # Awnings: no position limits, no slats
                for key in (*LIMIT_KEYS, *SLAT_KEYS):
                    user_input.pop(key, None)
            for key in SLAT_KEYS:
                if user_input.get(key) is not None:
                    user_input[key] = int(user_input[key])
            lowest = user_input.get(CONF_LOWEST_POSITION)
            highest = user_input.get(CONF_HIGHEST_POSITION)
            if highest is None or not user_input.get(CONF_HIGHEST_PROTECT):
                user_input.pop(CONF_HIGHEST_PROTECT, None)
            id_error = check_ids(
                self.hass,
                entry,
                subentry.subentry_id if subentry is not None else None,
                user_input[CONF_COVER],
                bool(user_input.get(CONF_HIDE_ORIGINAL)),
            )
            if user_input[CONF_COVER] in taken:
                errors[CONF_COVER] = "already_configured"
            elif id_error == ERROR_OWN_COVER:
                errors[CONF_COVER] = id_error
            elif id_error is not None:
                errors[CONF_HIDE_ORIGINAL] = id_error
            elif (lowest is not None or highest is not None) and not _supports(
                self.hass, user_input[CONF_COVER], CoverEntityFeature.SET_POSITION
            ):
                errors["base"] = "no_position"
            elif lowest is not None and highest is not None and lowest >= highest:
                errors["base"] = "limits_order"
            elif user_input.get(CONF_TILT_STEPS) and not _supports(
                self.hass, user_input[CONF_COVER], CoverEntityFeature.SET_TILT_POSITION
            ):
                errors["base"] = "no_tilt"
            else:
                self._take_basics(subentry, values, user_input)
                return await self.async_step_shade()
            # A delay left empty is missing from the input
            delays = (CONF_SHADE_DELAY, CONF_OPEN_DELAY)
            values = {
                **{k: v for k, v in values.items() if k not in delays},
                **user_input,
            }
            own = {k: v for k, v in own.items() if k not in delays}
            own.update({k: user_input[k] for k in delays if k in user_input})
        schema = vol.Schema(
            {
                vol.Required(CONF_COVER, default=values.get(CONF_COVER)): COVER,
                _req(CONF_KIND, values, KIND_BLIND): _select(
                    [KIND_BLIND, KIND_AWNING], "kind"
                ),
                _req(CONF_HIDE_ORIGINAL, values, False): BOOL,
                vol.Required("sun_section"): section(
                    vol.Schema(
                        {
                            _opt(CONF_SUN_SENSOR, values): BINARY,
                            _req(CONF_IGNORE_SEASON, values, False): BOOL,
                        }
                    )
                ),
                vol.Required("delay_section"): section(
                    vol.Schema(
                        {
                            _opt(CONF_SHADE_DELAY, own): MINUTES,
                            _opt(CONF_SHADE_DELAY_ENABLE, values): BINARY,
                            _opt(CONF_OPEN_DELAY, own): MINUTES,
                            _opt(CONF_OPEN_DELAY_ENABLE, values): BINARY,
                        }
                    )
                ),
                vol.Required("protection_section"): section(
                    vol.Schema(
                        {
                            _opt(CONF_EXTRA_WIND_SENSORS, values): BINARIES,
                            _req(
                                CONF_RAIN_PROTECT,
                                values,
                                values.get(CONF_KIND) == KIND_AWNING,
                            ): BOOL,
                        }
                    )
                ),
                vol.Required("room_section"): section(
                    vol.Schema(
                        {
                            _opt(CONF_WINDOW_SENSORS, values): BINARIES,
                            _opt(CONF_OCCUPANCY_SENSORS, values): BINARIES,
                        }
                    )
                ),
                vol.Required("limits_section"): section(
                    vol.Schema(
                        {
                            _opt(CONF_LOWEST_POSITION, values): _number(1, 99, 1, "%"),
                            _opt(CONF_LOWEST_WHILE, values): BINARY,
                            _opt(CONF_HIGHEST_POSITION, values): _number(1, 99, 1, "%"),
                            _opt(CONF_HIGHEST_WHILE, values): BINARY,
                            _req(CONF_HIGHEST_PROTECT, values, False): BOOL,
                        }
                    ),
                    {
                        "collapsed": not any(
                            values.get(k) not in (None, "", False) for k in LIMIT_KEYS
                        )
                    },
                ),
                vol.Required("slats_section"): section(
                    vol.Schema(
                        {
                            _opt(CONF_TILT_STEPS, values): _number(1, 127),
                            _opt(CONF_TILT_REHOME, values): _number(0, 100),
                        }
                    ),
                    {
                        "collapsed": not any(
                            values.get(k) is not None for k in SLAT_KEYS
                        )
                    },
                ),
            }
        )
        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "error": error,
                **await _controller_defaults(self.hass, controller),
            },
        )

    def _take_basics(
        self,
        subentry: ConfigSubentry | None,
        values: dict[str, Any],
        user_input: dict[str, Any],
    ) -> None:
        """The basics form's input (checked) into the flow, with the stored
        values: the blind's own settings, rule differences and per-blind
        values."""
        own = {k: values[k] for k in OVERRIDABLE_DEFAULTS if values.get(k) is not None}
        self._subentry = subentry
        self._basics = {
            k: user_input[k]
            for k in BLIND_KEYS
            if user_input.get(k) not in (None, "", [])
        }
        self._basics.setdefault(CONF_IGNORE_SEASON, False)
        ids = {r[RULE_ID] for r in complete(self._controller.get(CONF_RULES))}
        stored = {k: values[k] for k in RULE_KEYS if values.get(k)}
        self._diffs, stale = _without_stale(stored, ids)
        self._stale += stale
        for key in (CONF_SHADE_DELAY, CONF_OPEN_DELAY):
            if user_input.get(key) is None:
                own.pop(key, None)
            else:
                own[key] = user_input[key]
        self._own = own
        self._values = {
            k: v
            for k, v in values.items()
            if v is not None and k not in OVERRIDABLE_DEFAULTS
        }

    async def async_step_shade(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """The shade action and manual override: the choices."""
        if user_input is not None:
            _apply_own_choices(user_input, self._own)
            return await self.async_step_values()
        own, merged = self._own, self._merged
        fields: dict[vol.Marker, Any] = {}
        if self._is_awning:
            current = own.get(CONF_AWNING_ACTION, FOLLOW)
            fields[vol.Required(CONF_AWNING_ACTION, default=current)] = _select(
                [FOLLOW, *AWNING_ACTIONS], "awning_action"
            )
        else:
            tilt = _supports_tilt(self.hass, self._basics.get(CONF_COVER))
            choices = [
                k for k, c in SHADE_CHOICES.items() if tilt or c[0] != ACTION_TILT
            ]
            current = (
                _shade_choice(merged, choices) if CONF_SHADE_ACTION in own else FOLLOW
            )
            fields[vol.Required(CONF_SHADE_CHOICE, default=current)] = _select(
                [FOLLOW, *choices], CONF_SHADE_CHOICE
            )
        current = (
            _override_choice(merged)
            if any(k in own for k in OVERRIDE_CHOICE_KEYS)
            else FOLLOW
        )
        fields[vol.Required(CONF_OVERRIDE_CHOICE, default=current)] = _select(
            [FOLLOW, OVERRIDE_OFF, *override_end_choices()], CONF_OVERRIDE_CHOICE
        )
        return self.async_show_form(
            step_id="shade",
            data_schema=vol.Schema(fields),
            description_placeholders=await _controller_defaults(
                self.hass, self._controller
            ),
        )

    async def async_step_values(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Only the values the choices need; skipped if there are none."""
        schema = self._values_schema()
        errors: dict[str, str] = {}
        error = ""
        if user_input is not None or not schema.schema:
            try:
                self._apply_values(user_input or {})
            except vol.Invalid as err:
                errors["base"] = "invalid_blind"
                error = str(err)
            else:
                return await self.async_step_rules()
        return self.async_show_form(
            step_id="values",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "error": error,
                **await _controller_defaults(self.hass, self._controller),
            },
        )

    def _own_value_fields(self) -> dict[vol.Marker, Any]:
        """The values form's fields that may follow the controller."""
        merged, awning = self._merged, self._is_awning
        return {
            **_position_fields(
                merged, blinds=not awning, awnings=awning, own=self._own
            ),
            **_override_value_fields(merged, own=self._own),
        }

    def _values_schema(self) -> vol.Schema:
        values = self._merged
        awning = self._is_awning
        fields = _position_fields(
            values, blinds=not awning, awnings=awning, own=self._own
        )
        if awning:
            fields[vol.Required(SECTION_AWNING)] = section(
                vol.Schema(_awning_fields(values, self._own))
            )
        if not awning:
            if _lifts(values) and values.get(CONF_LIFT_MODE) == LIFT_OPEN_LIMIT:
                fields[vol.Required(SECTION_OPEN_LIMIT)] = section(
                    vol.Schema(
                        _open_limit_fields(values, self._own, _behind_awning(values))
                    )
                )
            if _tilts(values) and values.get(CONF_TILT_MODE) == TILT_BLOCK_SUN:
                fields[vol.Required(SECTION_BLOCK_SUN)] = section(
                    vol.Schema(_block_sun_fields(values, self._own))
                )
        if override := _override_value_fields(values, own=self._own):
            fields[vol.Required(SECTION_OVERRIDE)] = section(vol.Schema(override))
        return vol.Schema(fields)

    def _apply_values(self, user_input: Mapping[str, Any]) -> None:
        """The values form into the settings (raises vol.Invalid)."""
        own_keys = [str(marker) for marker in self._own_value_fields()]
        sensors: dict[str, Any] = {}
        for name, fields in (
            (SECTION_BLOCK_SUN, _block_sun_fields({}, {})),
            (SECTION_OPEN_LIMIT, _open_limit_fields({}, {}, behind_awning=True)),
            (SECTION_AWNING, _awning_fields({}, {})),
        ):
            if name not in user_input:
                continue
            for key in map(str, fields):
                if key in BLIND_OPTIONAL_KEYS:
                    # An optional field left empty is missing from the input
                    sensors[key] = (user_input[name] or {}).get(key)
                else:
                    own_keys.append(key)
        for key in (CONF_FURTHEST_OUT, CONF_LEAST_OUT):
            if sensors.get(key) is not None:
                sensors[key] = int(sensors[key])
        if sensors.get(CONF_SHADED_BY) == []:
            sensors[CONF_SHADED_BY] = None
        flat = _shading_input(user_input)
        # An own value left empty follows the controller
        for key in own_keys:
            if (value := flat.get(key)) is None:
                self._own.pop(key, None)
            else:
                self._own[key] = value
        self._values.update(sensors)

    # rules: the blind's differences from the controller's list

    @property
    def _controller_rules(self) -> list[dict[str, Any]]:
        return complete(self._controller.get(CONF_RULES))

    @property
    def _rules(self) -> list[dict[str, Any]]:
        """The blind's list: the controller's with the draft differences."""
        return blind_rules(self._controller_rules, self._diffs)

    @property
    def _extra_ids(self) -> set[str]:
        return {r.get(RULE_ID) for r in self._diffs.get(CONF_RULES_ADDED) or []}

    async def _rule_texts(self) -> dict[str, str]:
        texts = await translation.async_get_translations(
            self.hass, self.hass.config.language, "selector", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.selector.blind_rules.options."
        return {
            key: texts.get(prefix + key, default)
            for key, default in BLIND_RULE_TEXTS.items()
        }

    async def _blind_rule_options(self) -> list[tuple[str, str]]:
        """The blind's rows, numbered as in its list, own ones marked."""
        texts = await self._rule_texts()
        changed = self._diffs.get(CONF_RULES_CHANGED) or {}
        options = []
        labels = await _label_texts(self.hass)
        for i, rule in enumerate(self._rules):
            label = _rule_label(i, rule, labels)
            if rule[RULE_ID] in self._extra_ids:
                label += " " + texts["extra"]
            elif rule[RULE_ID] in changed:
                label += " " + texts["own"]
            options.append((rule[RULE_ID], label))
        return options

    async def _rule_placeholders(self) -> dict[str, str]:
        texts = await self._rule_texts()
        lines = "\n".join(label for _, label in await self._blind_rule_options())
        removed = set(self._diffs.get(CONF_RULES_REMOVED) or [])
        if names := [
            r.get(RULE_NAME) or r[RULE_ID]
            for r in self._controller_rules
            if r[RULE_ID] in removed
        ]:
            lines += "\n\n" + texts["left_out"].format(names=", ".join(names))
        return {
            "stale": await _stale_text(self.hass, self._stale),
            "rules": lines,
            "preview": await self._preview(),
        }

    async def _preview(self) -> str:
        """Which row wins for this blind and its target, with the draft."""
        controller = getattr(self._get_entry(), "runtime_data", None)
        cover = self._basics.get(CONF_COVER)
        blind = next(
            (b for b in getattr(controller, "blinds", {}).values() if b.cover == cover),
            None,
        )
        if blind is None:
            return ""
        texts = await translation.async_get_translations(
            self.hass, self.hass.config.language, "selector", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.selector"

        def text(key: str) -> str:
            return texts.get(f"{prefix}.preview.options.{key}", PREVIEW_TEXTS[key])

        decision, target = await blind.async_preview(
            self._controller_rules, self._diffs
        )
        if decision.rule is not None and decision.index is not None:
            name = decision.rule.get(RULE_NAME) or decision.rule[RULE_ID]
            rule = text("rule").format(number=decision.index + 1, name=name)
        else:
            rule = text("no_rule")
        target_name = texts.get(f"{prefix}.target.options.{target}", target)
        if decision.simulation is not None:
            target_name = text("simulation").format(target=target_name)
        stored = {k: v for k, v in blind.settings.items() if k in RULE_KEYS and v}
        unsaved = {k: v for k, v in self._diffs.items() if v} != stored
        heading = text("blind_unsaved" if unsaved else "blind_saved")
        return f"{heading} {rule} → {target_name}"

    async def async_step_rules(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """The blind's rules: save, or change its differences."""
        options = ["save", "rule_pick_edit", "rule_add", "rule_leave_out"]
        if self._diffs.get(CONF_RULES_CHANGED):
            options.append("rule_reset")
        if self._diffs.get(CONF_RULES_ADDED):
            options.append("rule_delete")
        options += ["rule_yaml", "shade", "basics"]
        return self.async_show_menu(
            step_id="rules",
            menu_options=options,
            description_placeholders=await self._rule_placeholders(),
        )

    async def async_step_save(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Store the blind."""
        return self._finish()

    async def async_step_basics(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Back to the basics, with everything entered so far."""
        values = {**self._values, **self._own, **self._diffs, **self._basics}
        return await self._basics_form("basics", self._subentry, values, user_input)

    async def async_step_rule_pick_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick a row to edit."""
        if user_input is not None and user_input[CONF_RULE] == BACK:
            return await self.async_step_rules()
        if user_input is not None:
            self._rule_id = user_input[CONF_RULE]
            self._draft = copy.deepcopy(
                next(r for r in self._rules if r[RULE_ID] == self._rule_id)
            )
            return await self.async_step_rule_form()
        return self.async_show_form(
            step_id="rule_pick_edit",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_RULE): await _with_back(
                        self.hass, await self._blind_rule_options()
                    )
                }
            ),
            description_placeholders=await self._rule_placeholders(),
        )

    async def async_step_rule_add(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """A new row for this blind only."""
        self._rule_id = None
        self._draft = {}
        return await self.async_step_rule_form()

    async def async_step_rule_form(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Edit one row. A controller row becomes this blind's own version."""
        if user_input is not None and user_input.get(CONF_GO_BACK):
            return await self.async_step_rules()
        errors: dict[str, str] = {}
        error = ""
        new = self._rule_id is None
        extra = new or self._rule_id in self._extra_ids
        others = [r for r in self._rules if r[RULE_ID] != self._rule_id]
        if user_input is not None:
            user_input = _flat(user_input, keep="shade_action_section")
            if user_input.get(RULE_AFTER) == TOP:
                user_input[RULE_AFTER] = ""
            try:
                rule = await _rule_from_input(self.hass, user_input, self._draft)
            except vol.Invalid as err:
                errors["base"] = "invalid_rule"
                error = str(err)
                self._draft = {**self._draft, **user_input}
            else:
                if extra:
                    rule[RULE_AFTER] = user_input.get(RULE_AFTER, "")
                    added = [
                        r
                        for r in self._diffs.get(CONF_RULES_ADDED) or []
                        if r.get(RULE_ID) != rule[RULE_ID]
                    ]
                    self._diffs[CONF_RULES_ADDED] = [*added, rule]
                else:
                    changed = dict(self._diffs.get(CONF_RULES_CHANGED) or {})
                    changed[rule[RULE_ID]] = _own_version(rule)
                    self._diffs[CONF_RULES_CHANGED] = changed
                return await self.async_step_rules()
        if extra and not new:
            # Where it goes now: after the row above it in the blind's list
            ids = [r[RULE_ID] for r in self._rules]
            index = ids.index(self._rule_id)
            self._draft[RULE_AFTER] = ids[index - 1] if index > 0 else ""
        return self.async_show_form(
            step_id="rule_form",
            data_schema=_rule_schema(
                self._draft,
                others,
                new=new,
                place=extra,
                texts=await _label_texts(self.hass),
            ),
            errors=errors,
            description_placeholders={
                **await self._rule_placeholders(),
                "error": error,
            },
        )

    async def async_step_rule_leave_out(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Which of the controller's rows this blind leaves out."""
        if user_input is not None and user_input.get(CONF_GO_BACK):
            return await self.async_step_rules()
        if user_input is not None:
            self._diffs[CONF_RULES_REMOVED] = list(
                user_input.get(CONF_RULES_REMOVED) or []
            )
            return await self.async_step_rules()
        texts = await _label_texts(self.hass)
        rows = [
            (r[RULE_ID], _rule_label(i, r, texts))
            for i, r in enumerate(self._controller_rules)
        ]
        return self.async_show_form(
            step_id="rule_leave_out",
            data_schema=vol.Schema(
                {
                    **GO_BACK_FIELD,
                    _opt(CONF_RULES_REMOVED, self._diffs): _labelled(
                        rows, multiple=True
                    ),
                }
            ),
            description_placeholders=await self._rule_placeholders(),
        )

    async def async_step_rule_reset(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Use the controller's row again instead of the blind's own version."""
        changed = dict(self._diffs.get(CONF_RULES_CHANGED) or {})
        if user_input is not None and user_input[CONF_RULE] == BACK:
            return await self.async_step_rules()
        if user_input is not None:
            changed.pop(user_input[CONF_RULE], None)
            self._diffs[CONF_RULES_CHANGED] = changed
            return await self.async_step_rules()
        texts = await _label_texts(self.hass)
        rows = [
            (r[RULE_ID], _rule_label(i, r, texts))
            for i, r in enumerate(self._controller_rules)
            if r[RULE_ID] in changed
        ]
        return self.async_show_form(
            step_id="rule_reset",
            data_schema=vol.Schema(
                {vol.Required(CONF_RULE): await _with_back(self.hass, rows)}
            ),
            description_placeholders=await self._rule_placeholders(),
        )

    async def async_step_rule_delete(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Delete a row of this blind's own."""
        added = list(self._diffs.get(CONF_RULES_ADDED) or [])
        if user_input is not None and user_input[CONF_RULE] == BACK:
            return await self.async_step_rules()
        if user_input is not None:
            self._diffs[CONF_RULES_ADDED] = [
                r for r in added if r.get(RULE_ID) != user_input[CONF_RULE]
            ]
            return await self.async_step_rules()
        texts = await _label_texts(self.hass)
        rows = [
            (r[RULE_ID], _rule_label(i, r, texts))
            for i, r in enumerate(self._rules)
            if r[RULE_ID] in self._extra_ids
        ]
        return self.async_show_form(
            step_id="rule_delete",
            data_schema=vol.Schema(
                {vol.Required(CONF_RULE): await _with_back(self.hass, rows)}
            ),
            description_placeholders=await self._rule_placeholders(),
        )

    async def async_step_rule_yaml(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """The differences as YAML."""
        errors: dict[str, str] = {}
        error = ""
        if user_input is not None and user_input.get(CONF_GO_BACK):
            return await self.async_step_rules()
        if user_input is not None:
            try:
                self._diffs = await self._rules_from_input(user_input)
            except vol.Invalid as err:
                errors["base"] = "invalid_blind"
                error = str(err)
            else:
                return await self.async_step_rules()
        values = {**self._diffs, **(user_input or {})}
        texts = await _label_texts(self.hass)
        rows = [
            (r[RULE_ID], _rule_label(i, r, texts))
            for i, r in enumerate(self._controller_rules)
        ]
        return self.async_show_form(
            step_id="rule_yaml",
            data_schema=vol.Schema(
                {
                    **GO_BACK_FIELD,
                    _opt(CONF_RULES_REMOVED, values): _labelled(rows, multiple=True),
                    _opt(CONF_RULES_ADDED, values): YAML,
                    _opt(CONF_RULES_CHANGED, values): YAML,
                }
            ),
            errors=errors,
            description_placeholders={"error": error},
        )

    def _finish(self) -> SubentryFlowResult:
        """Store the basics, the blind's own settings (everything else follows
        the controller) and the per-blind values."""
        data = dict(self._basics)
        data.update({k: v for k, v in self._diffs.items() if v})
        data.update(self._own)
        other = BEHIND_AWNING_KEYS if self._is_awning else AWNING_KEYS
        for key in BLIND_OPTIONAL_KEYS:
            if key not in other and self._values.get(key) not in (None, "", []):
                data[key] = self._values[key]
        cover = data[CONF_COVER]
        if self._subentry is None:
            return self.async_create_entry(
                title=_cover_title(self.hass, cover), data=data, unique_id=cover
            )
        return self.async_update_and_abort(
            self._get_entry(), self._subentry, data=data, unique_id=cover
        )

    async def _rules_from_input(self, rules: Any) -> dict[str, Any]:
        """The rule differences to store (raises vol.Invalid)."""
        rules = dict(rules or {})
        data: dict[str, Any] = {}
        if removed := rules.get(CONF_RULES_REMOVED):
            data[CONF_RULES_REMOVED] = list(removed)
        if added := rules.get(CONF_RULES_ADDED):
            data[CONF_RULES_ADDED] = await validate_rules(self.hass, added)
        if changed := rules.get(CONF_RULES_CHANGED):
            if not isinstance(changed, dict):
                raise vol.Invalid("rule changes: a mapping of rule id to fields")
            for rule_id, fields in changed.items():
                if not isinstance(fields, dict):
                    raise vol.Invalid(f"rule changes for '{rule_id}': fields expected")
                for key in (RULE_CONDITIONS, RULE_WAIT_WHILE, RULE_KEEP_WHILE):
                    if fields.get(key):
                        try:
                            await _validate_conditions(self.hass, fields[key])
                        except vol.Invalid as err:
                            raise vol.Invalid(
                                f"rule '{rule_id}', {key}: {err}"
                            ) from err
            data[CONF_RULES_CHANGED] = changed
        ids = {r[RULE_ID] for r in complete(self._controller.get(CONF_RULES))}
        return _without_stale(data, ids)[0]
