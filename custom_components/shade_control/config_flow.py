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
    CONF_EXTRA_WIND_SENSORS,
    CONF_IGNORE_SEASON,
    CONF_KIND,
    CONF_LIFT_CHANGE,
    CONF_LIFT_INTERVAL,
    CONF_LIFT_MODE,
    CONF_MIN_ANGLE,
    CONF_OPEN_DELAY,
    CONF_OPEN_DELAY_ENABLE,
    CONF_OPEN_LIMIT_SENSOR,
    CONF_OVERRIDE_ENABLED,
    CONF_OVERRIDE_END,
    CONF_OVERRIDE_MINUTES,
    CONF_OVERRIDE_TIME,
    CONF_POSITION_GLASS_BOTTOM,
    CONF_POSITION_GLASS_TOP,
    CONF_PROFILE_SENSOR,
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
    CONF_SHADE_SENSOR,
    CONF_SHADE_TILT,
    CONF_SLAT_SPACING,
    CONF_SLAT_WIDTH,
    CONF_TILT_CALIBRATION,
    CONF_TILT_MARGIN,
    CONF_TILT_MODE,
    CONF_TRAVEL_TIME,
    CONF_WIND_HOLD,
    CONF_WIND_SENSORS,
    DOMAIN,
    END_MINUTES,
    END_TARGET_CHANGE,
    END_TIME,
    KIND_AWNING,
    KIND_BLIND,
    LIFT_FIXED,
    LIFT_OPEN_LIMIT,
    RULE_AFTER,
    RULE_BLIND_CONDITIONS,
    RULE_CONDITIONS,
    RULE_ID,
    RULE_KEEP,
    RULE_KEEP_WHILE,
    RULE_NAME,
    RULE_TARGET,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    RULE_WIND,
    SUBENTRY_BLIND,
    TARGETS,
    TILT_BLOCK_SUN,
    TILT_FIXED,
)
from .rules import (
    RECIPES,
    REQUIRED,
    builtin,
    complete,
    insert_index,
    move,
    new_rule_id,
    recipe_row,
)
from .schema import (
    BLIND_ONLY_DEFAULTS,
    OVERRIDABLE_DEFAULTS,
    OVERRIDE_DEFAULTS,
    RULES_SCHEMA,
    SHADE_ACTION_DEFAULTS,
    SHADE_ACTION_SCHEMA,
    blind_only_differences,
    blind_settings,
    controller_options,
    override_end_choices,
)

_LOGGER = logging.getLogger(__name__)

TITLE = "Shade control"
CONF_COVERS = "covers"
CONF_USE_SUGGESTIONS = "use_suggestions"
CONF_RULE = "rule"
CONF_DIRECTION = "direction"
CONF_RECIPE = "recipe"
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
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=lo,
            max=hi,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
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
}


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


def suggest(hass: HomeAssistant, cover: str) -> dict[str, Any]:
    """Settings suggested for a cover: kind, shade sensor, open-delay enable,
    profile-angle and open-limit sensors."""
    result: dict[str, Any] = {CONF_KIND: _kind_of(hass, cover)}
    names = _cover_names(hass, cover)
    area = _area_of(hass, cover)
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
            (CONF_SHADE_SENSOR, "sunshine"),
            (CONF_OPEN_DELAY_ENABLE, "clear_sky_sun"),
            (CONF_PROFILE_SENSOR, "profile_angle"),
            (CONF_OPEN_LIMIT_SENSOR, "clear_sky_open_limit"),
        ):
            if suffix in match:
                result[key] = match[suffix]
        if CONF_SHADE_SENSOR not in result and "clear_sky_sun" in match:
            result[CONF_SHADE_SENSOR] = match["clear_sky_sun"]
        return result
    # Without sun_exposure: a binary sensor on a device with the cover's
    # name, or the only one in the cover's area.
    devices = dr.async_get(hass)
    named: list[str] = []
    in_area: list[str] = []
    for ent in er.async_get(hass).entities.values():
        if ent.domain != "binary_sensor" or ent.disabled:
            continue
        dev = devices.async_get(ent.device_id) if ent.device_id else None
        if dev is not None and _norm(dev.name_by_user or dev.name) in names:
            named.append(ent.entity_id)
        elif area is not None and (ent.area_id or (dev and dev.area_id)) == area:
            in_area.append(ent.entity_id)
    if len(named) == 1:
        result[CONF_SHADE_SENSOR] = named[0]
    elif not named and len(in_area) == 1:
        result[CONF_SHADE_SENSOR] = in_area[0]
    return result


def _kind_of(hass: HomeAssistant, cover: str) -> str:
    state = hass.states.get(cover)
    if (
        state is not None
        and state.attributes.get(ATTR_DEVICE_CLASS) == CoverDeviceClass.AWNING
    ):
        return KIND_AWNING
    return KIND_BLIND


def _supports_tilt(hass: HomeAssistant, cover: str | None) -> bool:
    state = hass.states.get(cover or "")
    if state is None:
        return False
    return bool(
        int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0))
        & CoverEntityFeature.SET_TILT_POSITION
    )


def _cover_title(hass: HomeAssistant, cover: str) -> str:
    state = hass.states.get(cover)
    if state is not None and state.name:
        return state.name
    return split_entity_id(cover)[1].replace("_", " ").title()


def blind_data(
    hass: HomeAssistant, cover: str, use_suggestions: bool = True
) -> dict[str, Any]:
    """A new blind's data for bulk add."""
    data: dict[str, Any] = {CONF_COVER: cover}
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
                CONF_SHADE_SENSOR,
                CONF_OPEN_DELAY_ENABLE,
                CONF_PROFILE_SENSOR,
                CONF_OPEN_LIMIT_SENSOR,
            )
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _new_subentries(
    hass: HomeAssistant, covers: list[str], use: bool, taken: set[str]
) -> list[dict[str, Any]]:
    return [
        {
            "subentry_type": SUBENTRY_BLIND,
            "data": blind_data(hass, cover, use),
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


def _rule_label(index: int, rule: Mapping[str, Any]) -> str:
    name = rule.get(RULE_NAME) or rule[RULE_ID]
    return f"{index + 1}. {name} → {rule.get(RULE_TARGET)}"


def _rules_text(rules: list[dict[str, Any]]) -> str:
    return "\n".join(f"- {_rule_label(i, r)}" for i, r in enumerate(rules))


# The preview's texts (selector.preview in translations/; English fallback)
PREVIEW_TEXTS = {
    "saved": "With the current states:",
    "unsaved": "With the current states and your unsaved changes (waits not counted):",
    "rule": "rule {number} ({name})",
    "no_rule": "no rule",
    "no_blinds": "(no blinds running)",
}


async def _preview(
    hass: HomeAssistant, entry: ConfigEntry, rules: list[dict[str, Any]]
) -> str:
    """Which rule wins for each blind with the current states. For the
    saved list that's what the blinds decided; for an unsaved one (the
    options flow's draft) it's worked out without waits."""
    texts = await translation.async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.selector"

    def text(key: str) -> str:
        return texts.get(f"{prefix}.preview.options.{key}", PREVIEW_TEXTS[key])

    def target_name(target: str) -> str:
        return texts.get(f"{prefix}.target.options.{target}", target)

    controller = getattr(entry, "runtime_data", None)
    blinds = getattr(controller, "blinds", None)
    if not blinds:
        return text("no_blinds")
    saved = complete(controller_options(entry.options).get(CONF_RULES))
    unsaved = complete(rules) != saved
    lines = [text("unsaved" if unsaved else "saved")]
    for blind in blinds.values():
        if unsaved:
            decision, target = await blind.async_preview(rules)
        else:
            decision, target = blind.decision, blind.target
        if decision.rule is not None and decision.index is not None:
            name = decision.rule.get(RULE_NAME) or decision.rule[RULE_ID]
            rule = text("rule").format(number=decision.index + 1, name=name)
        else:
            rule = text("no_rule")
        lines.append(f"- {blind.name}: {rule} → {target_name(target)}")
    return "\n".join(lines)


# --- forms -----------------------------------------------------------------


def _settings_schema(values: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            _opt(CONF_SEASON_SENSOR, values): SEASON_INPUT,
            _req(CONF_SEASON_THRESHOLD, values, 16.0): _number(-30, 50, 0.5, "°C"),
            _req(CONF_SEASON_HYSTERESIS, values, 1.0): _number(0, 10, 0.1, "K"),
            _opt(CONF_WIND_SENSORS, values): BINARIES,
            _req(CONF_WIND_HOLD, values, 10): MINUTES,
            _req(CONF_SHADE_DELAY, values, 0): MINUTES,
            _req(CONF_OPEN_DELAY, values, 15): MINUTES,
            _req(CONF_COMMAND_GAP, values, 2.0): _number(0, 10, 0.1, "s"),
        }
    )


def _shade_action_fields(
    values: Mapping[str, Any], tilt: bool = True
) -> dict[vol.Marker, Any]:
    actions = BLIND_ACTIONS if tilt else [a for a in BLIND_ACTIONS if a != "tilt"]
    return {
        _req(CONF_SHADE_ACTION, values, ACTION_FAVOURITE): _select(
            actions, "shade_action"
        ),
        _req(CONF_SHADE_POSITION, values, 0): PERCENT,
        _req(CONF_SHADE_TILT, values, 50): PERCENT,
        _req(CONF_TILT_MODE, values, TILT_FIXED): _select(
            [TILT_FIXED, TILT_BLOCK_SUN], "tilt_mode"
        ),
        _req(CONF_LIFT_MODE, values, LIFT_FIXED): _select(
            [LIFT_FIXED, LIFT_OPEN_LIMIT], "lift_mode"
        ),
        _req(CONF_AWNING_ACTION, values, "open"): _select(
            AWNING_ACTIONS, "awning_action"
        ),
        _req(CONF_AWNING_POSITION, values, 50): PERCENT,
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
    action = values.get(CONF_SHADE_ACTION, ACTION_FAVOURITE)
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
            CONF_TRAVEL_TIME,
        )
    }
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
    is_builtin: bool,
) -> vol.Schema:
    if is_builtin:
        return vol.Schema({_req(RULE_NAME, values, ""): TEXT})
    fields: dict[vol.Marker, Any] = {
        _req(RULE_NAME, values, ""): TEXT,
        _opt(RULE_BLIND_CONDITIONS, values): _select(
            BLIND_CONDITIONS, "blind_condition", multiple=True
        ),
        _opt(RULE_CONDITIONS, values): CONDITIONS,
        _req(RULE_TARGET, values, "hold"): _select(TARGETS, "target"),
        _opt(RULE_WAIT, values): MINUTES,
        _opt(RULE_WAIT_WHILE, values): CONDITIONS,
        _opt(RULE_KEEP, values): MINUTES,
        _opt(RULE_KEEP_WHILE, values): CONDITIONS,
    }
    action = dict(values.get("shade_action") or {})
    fields[vol.Required("shade_action_section")] = section(
        vol.Schema(
            {
                vol.Required(CONF_OWN_SHADE_ACTION, default=bool(action)): BOOL,
                **_shade_action_fields(action),
            }
        ),
        {"collapsed": not action},
    )
    if new:
        options = [("", "At the top")] + [
            (r[RULE_ID], f"After {_rule_label(i, r)}") for i, r in enumerate(rules)
        ]
        index = insert_index(rules, values.get(RULE_AFTER))
        default = rules[index - 1][RULE_ID] if index > 0 else ""
        fields[vol.Required(RULE_AFTER, default=default)] = _labelled(options)
    return vol.Schema(fields)


async def _rule_from_input(
    hass: HomeAssistant, user_input: Mapping[str, Any], base: Mapping[str, Any]
) -> dict[str, Any]:
    """A user row from the rule form (raises vol.Invalid)."""
    rule: dict[str, Any] = {
        RULE_ID: base.get(RULE_ID) or new_rule_id(),
        RULE_NAME: user_input.get(RULE_NAME, ""),
        RULE_BLIND_CONDITIONS: list(user_input.get(RULE_BLIND_CONDITIONS) or []),
        RULE_CONDITIONS: await _validate_conditions(
            hass, user_input.get(RULE_CONDITIONS)
        ),
        RULE_TARGET: user_input.get(RULE_TARGET, "hold"),
    }
    for key in (RULE_WAIT, RULE_KEEP):
        if user_input.get(key):
            rule[key] = float(user_input[key])
    for key in (RULE_WAIT_WHILE, RULE_KEEP_WHILE):
        if user_input.get(key):
            rule[key] = await _validate_conditions(hass, user_input[key])
    action = dict(user_input.get("shade_action_section") or {})
    if action.pop(CONF_OWN_SHADE_ACTION, False):
        rule["shade_action"] = SHADE_ACTION_SCHEMA(action)
    return rule


# --- config flow -----------------------------------------------------------


class ShadeControlConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the controller, optionally with a first set of blinds."""

    VERSION = 1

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
                    vol.Optional(CONF_SEASON_SENSOR): SEASON_INPUT,
                    vol.Optional(CONF_SEASON_THRESHOLD, default=16.0): _number(
                        -30, 50, 0.5, "°C"
                    ),
                    vol.Optional(CONF_WIND_SENSORS): BINARIES,
                }
            ),
        )

    async def async_step_confirm_blinds(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show what was matched for each cover."""
        if user_input is not None:
            use = user_input.get(CONF_USE_SUGGESTIONS, True)
            return self._create(_new_subentries(self.hass, self._covers, use, set()))
        return self.async_show_form(
            step_id="confirm_blinds",
            data_schema=vol.Schema(
                {vol.Required(CONF_USE_SUGGESTIONS, default=True): BOOL}
            ),
            description_placeholders={
                "matches": _matches_table(self.hass, self._covers)
            },
        )

    def _create(self, subentries: list[dict[str, Any]]) -> ConfigFlowResult:
        return self.async_create_entry(
            title=TITLE, data={}, options=self._options, subentries=subentries
        )


# --- options flow ----------------------------------------------------------


class ShadeControlOptionsFlow(OptionsFlow):
    """The controller's settings, rule list, and adding blinds."""

    def __init__(self) -> None:
        """Edits collect in _options until Save."""
        self._options: dict[str, Any] | None = None
        self._rule_id: str | None = None
        self._draft: dict[str, Any] = {}
        self._covers: list[str] = []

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
        """The main menu."""
        _ = self.options
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "settings",
                "shade_action",
                "override",
                "rules",
                "add_blinds",
                "save",
            ],
        )

    async def async_step_save(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Store everything (the entry reloads)."""
        return self.async_create_entry(data=self.options)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Shading season, wind, delays, pause between commands."""
        if user_input is not None:
            # group_covers: an option that was removed
            for key in (CONF_SEASON_SENSOR, CONF_WIND_SENSORS, "group_covers"):
                self.options.pop(key, None)
            self.options.update(
                {k: v for k, v in user_input.items() if v not in (None, "")}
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
        fields = _position_fields(values, blinds=True, awnings=True)
        if user_input is not None or not fields:
            self.options.update(user_input or {})
            return await self.async_step_init()
        return self.async_show_form(
            step_id="shade_action_values", data_schema=vol.Schema(fields)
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
                "init",
            ],
        )

    def _rule_options(self, removable: bool = False) -> list[tuple[str, str]]:
        return [
            (r[RULE_ID], _rule_label(i, r))
            for i, r in enumerate(self.rules)
            if not removable or r[RULE_ID] not in REQUIRED
        ]

    async def _placeholders(self) -> dict[str, str]:
        return {
            "rules": _rules_text(self.rules),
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
                ),
            )
            return await self.async_step_rule_form()
        return self.async_show_form(
            step_id="rule_recipe",
            data_schema=vol.Schema(
                {vol.Required(CONF_RECIPE): _select(list(RECIPES), "recipe")}
            ),
        )

    async def async_step_rule_pick_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a row to edit."""
        if user_input is not None:
            self._rule_id = user_input[CONF_RULE]
            self._draft = next(r for r in self.rules if r[RULE_ID] == self._rule_id)
            return await self.async_step_rule_form()
        return self.async_show_form(
            step_id="rule_pick_edit",
            data_schema=vol.Schema(
                {vol.Required(CONF_RULE): _labelled(self._rule_options())}
            ),
            description_placeholders=await self._placeholders(),
        )

    async def async_step_rule_form(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit one row: when (blind conditions and conditions) → target, timing."""
        errors: dict[str, str] = {}
        error = ""
        is_builtin = builtin(self._draft) is not None
        new = self._rule_id is None
        if user_input is not None:
            if is_builtin:
                for rule in self.rules:
                    if rule[RULE_ID] == self._rule_id:
                        rule[RULE_NAME] = user_input.get(RULE_NAME) or rule[RULE_NAME]
                return await self.async_step_rules()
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
                self._draft, self.rules, new=new, is_builtin=is_builtin
            ),
            errors=errors,
            description_placeholders={**await self._placeholders(), "error": error},
        )

    async def async_step_rule_move(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Move a row up or down."""
        if user_input is not None:
            step = -1 if user_input[CONF_DIRECTION] == "up" else 1
            self.options[CONF_RULES] = move(self.rules, user_input[CONF_RULE], step)
            return await self.async_step_rules()
        return self.async_show_form(
            step_id="rule_move",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_RULE): _labelled(self._rule_options()),
                    vol.Required(CONF_DIRECTION, default="up"): _select(
                        ["up", "down"], "direction"
                    ),
                }
            ),
            description_placeholders=await self._placeholders(),
        )

    async def async_step_rule_delete(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Delete a row (wind protection can't be deleted)."""
        if user_input is not None:
            self.options[CONF_RULES] = [
                r
                for r in self.rules
                if r[RULE_ID] != user_input[CONF_RULE] or r[RULE_ID] in REQUIRED
            ]
            return await self.async_step_rules()
        return self.async_show_form(
            step_id="rule_delete",
            data_schema=vol.Schema(
                {vol.Required(CONF_RULE): _labelled(self._rule_options(removable=True))}
            ),
            description_placeholders=await self._placeholders(),
        )

    async def async_step_rule_yaml(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the whole list as YAML."""
        errors: dict[str, str] = {}
        error = ""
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
                {vol.Required(CONF_YAML, default=copy.deepcopy(self.rules)): YAML}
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
            for sub in _new_subentries(self.hass, self._covers, use, taken):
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
            data_schema=vol.Schema(
                {vol.Required(CONF_USE_SUGGESTIONS, default=True): BOOL}
            ),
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
SECTION_RULES = "rules"
BLIND_KEYS = (
    CONF_COVER,
    CONF_KIND,
    CONF_SHADE_SENSOR,
    CONF_SHADE_DELAY_ENABLE,
    CONF_OPEN_DELAY_ENABLE,
    CONF_IGNORE_SEASON,
    CONF_EXTRA_WIND_SENSORS,
)
# Optional per-blind values without a default: empty removes them
BLIND_OPTIONAL_KEYS = (
    CONF_PROFILE_SENSOR,
    CONF_MIN_ANGLE,
    CONF_OPEN_LIMIT_SENSOR,
    CONF_POSITION_GLASS_TOP,
    CONF_POSITION_GLASS_BOTTOM,
)
RULE_KEYS = (CONF_RULES_REMOVED, CONF_RULES_ADDED, CONF_RULES_CHANGED)


def _calibration_text(points: Any) -> str:
    try:
        return ", ".join(f"{a:g}:{t:g}" for a, t in points)
    except (TypeError, ValueError):
        return "0:100, 75:0"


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


def _block_sun_fields(values: Mapping[str, Any]) -> dict[vol.Marker, Any]:
    return {
        _opt(CONF_PROFILE_SENSOR, values): NUMERIC,
        _req(CONF_SLAT_WIDTH, values, 80): _number(1, 500, 1, "mm"),
        _req(CONF_SLAT_SPACING, values, 70): _number(1, 500, 1, "mm"),
        vol.Required(
            CONF_TILT_CALIBRATION,
            default=_calibration_text(values.get(CONF_TILT_CALIBRATION)),
        ): TEXT,
        _req(CONF_TILT_MARGIN, values, 5): _number(0, 45, 0.5, "°"),
        _opt(CONF_MIN_ANGLE, values): _number(0, 90, 1, "°"),
        _req(CONF_RETILT_CHANGE, values, 5): PERCENT,
        _req(CONF_RETILT_INTERVAL, values, 10): MINUTES,
    }


def _open_limit_fields(values: Mapping[str, Any]) -> dict[vol.Marker, Any]:
    return {
        _opt(CONF_OPEN_LIMIT_SENSOR, values): NUMERIC,
        _opt(CONF_POSITION_GLASS_TOP, values): PERCENT,
        _opt(CONF_POSITION_GLASS_BOTTOM, values): PERCENT,
        _req(CONF_LIFT_CHANGE, values, 5): PERCENT,
        _req(CONF_LIFT_INTERVAL, values, 10): MINUTES,
    }


class BlindSubentryFlow(ConfigSubentryFlow):
    """Add or edit a blind (or awning) in three steps: the basics, the
    shade action and override choices, then only the values those need."""

    def __init__(self) -> None:
        """Start empty."""
        self._cover: str | None = None
        self._subentry: ConfigSubentry | None = None
        self._basics: dict[str, Any] = {}  # BLIND_KEYS and rule differences
        self._own: dict[str, Any] = {}  # overridable settings set for this blind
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
        values = {CONF_COVER: self._cover, **suggest(self.hass, self._cover)}
        return await self._basics_form("details", None, values, user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Edit a blind: the basics."""
        subentry = self._get_reconfigure_subentry()
        return await self._basics_form(
            "reconfigure", subentry, dict(subentry.data), user_input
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
            taken = _covers_taken(entry)
            if subentry is not None:
                taken -= {subentry.data.get(CONF_COVER)}
            try:
                rules = await self._rules_from_input(user_input.get(SECTION_RULES))
            except vol.Invalid as err:
                errors["base"] = "invalid_blind"
                error = str(err)
            else:
                if user_input[CONF_COVER] in taken:
                    errors[CONF_COVER] = "already_configured"
                else:
                    self._subentry = subentry
                    self._basics = {
                        k: user_input[k]
                        for k in BLIND_KEYS
                        if user_input.get(k) not in (None, "", [])
                    }
                    self._basics.setdefault(CONF_IGNORE_SEASON, False)
                    self._basics.update(rules)
                    for key in (CONF_SHADE_DELAY, CONF_OPEN_DELAY):
                        if user_input.get(key) is None:
                            own.pop(key, None)
                        else:
                            own[key] = user_input[key]
                    self._own = own
                    self._values = {
                        **BLIND_ONLY_DEFAULTS,
                        **{
                            k: v
                            for k, v in values.items()
                            if v is not None and k not in OVERRIDABLE_DEFAULTS
                        },
                    }
                    return await self.async_step_shade()
            # A delay left empty is missing from the input
            delays = (CONF_SHADE_DELAY, CONF_OPEN_DELAY)
            values = {
                **{k: v for k, v in values.items() if k not in delays},
                **user_input,
                **(user_input.get(SECTION_RULES) or {}),
            }
            own = {k: v for k, v in own.items() if k not in delays}
            own.update({k: user_input[k] for k in delays if k in user_input})
        rules_values = {k: values.get(k) for k in RULE_KEYS}
        removable = [
            (r[RULE_ID], _rule_label(i, r))
            for i, r in enumerate(complete(controller.get(CONF_RULES)))
            if r[RULE_ID] != RULE_WIND
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_COVER, default=values.get(CONF_COVER)): COVER,
                _req(CONF_KIND, values, KIND_BLIND): _select(
                    [KIND_BLIND, KIND_AWNING], "kind"
                ),
                _opt(CONF_SHADE_SENSOR, values): BINARY,
                _opt(CONF_SHADE_DELAY, own): MINUTES,
                _opt(CONF_SHADE_DELAY_ENABLE, values): BINARY,
                _opt(CONF_OPEN_DELAY, own): MINUTES,
                _opt(CONF_OPEN_DELAY_ENABLE, values): BINARY,
                _req(CONF_IGNORE_SEASON, values, False): BOOL,
                _opt(CONF_EXTRA_WIND_SENSORS, values): BINARIES,
                vol.Required(SECTION_RULES): section(
                    vol.Schema(
                        {
                            _opt(CONF_RULES_REMOVED, rules_values): _labelled(
                                removable, multiple=True
                            ),
                            _opt(CONF_RULES_ADDED, rules_values): YAML,
                            _opt(CONF_RULES_CHANGED, rules_values): YAML,
                        }
                    ),
                    {"collapsed": True},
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
                return self._finish()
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
        if not awning:
            if _lifts(values) and values.get(CONF_LIFT_MODE) == LIFT_OPEN_LIMIT:
                fields[vol.Required(SECTION_OPEN_LIMIT)] = section(
                    vol.Schema(_open_limit_fields(values))
                )
            if _tilts(values) and values.get(CONF_TILT_MODE) == TILT_BLOCK_SUN:
                fields[vol.Required(SECTION_BLOCK_SUN)] = section(
                    vol.Schema(_block_sun_fields(values))
                )
        if override := _override_value_fields(values, own=self._own):
            fields[vol.Required(SECTION_OVERRIDE)] = section(vol.Schema(override))
        return vol.Schema(fields)

    def _apply_values(self, user_input: Mapping[str, Any]) -> None:
        """The values form into the settings (raises vol.Invalid)."""
        own_keys = [str(marker) for marker in self._own_value_fields()]
        flat = {k: v for k, v in user_input.items() if not isinstance(v, dict)}
        for name in (SECTION_BLOCK_SUN, SECTION_OPEN_LIMIT, SECTION_OVERRIDE):
            if name not in user_input:
                continue
            part = dict(user_input[name] or {})
            # An optional field left empty is missing from the input
            shown = (
                _block_sun_fields({})
                if name == SECTION_BLOCK_SUN
                else _open_limit_fields({})
                if name == SECTION_OPEN_LIMIT
                else {}
            )
            for marker in shown:
                if str(marker) in BLIND_OPTIONAL_KEYS:
                    part.setdefault(str(marker), None)
            flat.update(part)
        if CONF_TILT_CALIBRATION in flat:
            flat[CONF_TILT_CALIBRATION] = _parse_calibration_text(
                str(flat[CONF_TILT_CALIBRATION])
            )
        # An own value left empty follows the controller
        for key in own_keys:
            if (value := flat.pop(key, None)) is None:
                self._own.pop(key, None)
            else:
                self._own[key] = value
        self._values.update(flat)

    def _finish(self) -> SubentryFlowResult:
        """Store the basics, the blind's own settings (everything else follows
        the controller) and the per-blind values."""
        data = dict(self._basics)
        data.update(self._own)
        data.update(blind_only_differences(self._values))
        for key in BLIND_OPTIONAL_KEYS:
            if self._values.get(key) not in (None, ""):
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
            data[CONF_RULES_REMOVED] = [r for r in removed if r not in REQUIRED]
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
        return data
