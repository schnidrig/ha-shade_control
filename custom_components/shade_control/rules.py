"""The rule list: built-in rows, blind conditions, recipes, and merging the
controller's list with a blind's differences.

A rule is a plain dict (stored in the config entry):

    id          stable id; per-blind differences refer to it
    name        shown in the trace and the options flow
    builtin     the id of a built-in row (its condition is fixed)
    blind_conditions  checked on each blind's own sensors and state
                (const.BLIND_CONDITIONS), ANDed
    conditions  Home Assistant conditions (the automation editor's), ANDed
    target      open / closed / shade / protected / hold (mode: built-in)
    shade_action optional: the row's own shade action (see schema.py)
    wait, wait_while  minutes before it applies, only while these conditions
    keep, keep_while  minutes it keeps applying after its condition ends

The built-in sun row takes its timing from the blind (shade delay, open
delay and their enable sensors) instead of wait/keep.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
from typing import Any
import uuid

from .const import (
    BC_MASTER_OFF,
    BC_MODE_MANUAL,
    BC_MODE_SET,
    BC_OVERRIDE,
    BC_SEASON,
    BC_SHADE,
    BC_WIND,
    CONF_IGNORE_SEASON,
    CONF_RULES_ADDED,
    CONF_RULES_CHANGED,
    CONF_RULES_REMOVED,
    RULE_AFTER,
    RULE_BLIND_CONDITIONS,
    RULE_BUILTIN,
    RULE_CONDITIONS,
    RULE_DEFAULT,
    RULE_ID,
    RULE_KEEP,
    RULE_KEEP_WHILE,
    RULE_MASTER,
    RULE_MODE_MANUAL,
    RULE_MODE_SET,
    RULE_NAME,
    RULE_OVERRIDE,
    RULE_SUN,
    RULE_TARGET,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    RULE_WIND,
    TARGET_CLOSED,
    TARGET_HOLD,
    TARGET_MODE,
    TARGET_OPEN,
    TARGET_PROTECTED,
    TARGET_SHADE,
)

# Fields a per-blind change may set
CHANGEABLE = (
    RULE_NAME,
    RULE_BLIND_CONDITIONS,
    RULE_CONDITIONS,
    RULE_TARGET,
    "shade_action",
    RULE_WAIT,
    RULE_WAIT_WHILE,
    RULE_KEEP,
    RULE_KEEP_WHILE,
)


def _builtin(
    rule_id: str, name: str, blind_conditions: list[str], target: str
) -> dict[str, Any]:
    return {
        RULE_ID: rule_id,
        RULE_NAME: name,
        RULE_BUILTIN: rule_id,
        RULE_BLIND_CONDITIONS: blind_conditions,
        RULE_CONDITIONS: [],
        RULE_TARGET: target,
    }


BUILTIN_RULES: dict[str, dict[str, Any]] = {
    r[RULE_ID]: r
    for r in (
        _builtin(RULE_WIND, "Wind protection", [BC_WIND], TARGET_PROTECTED),
        _builtin(RULE_MASTER, "Master switch off", [BC_MASTER_OFF], TARGET_HOLD),
        _builtin(RULE_OVERRIDE, "Manual override", [BC_OVERRIDE], TARGET_HOLD),
        _builtin(RULE_MODE_MANUAL, "Mode is manual", [BC_MODE_MANUAL], TARGET_HOLD),
        _builtin(
            RULE_MODE_SET, "Mode is open, closed or shade", [BC_MODE_SET], TARGET_MODE
        ),
        _builtin(RULE_SUN, "Sun", [BC_SHADE, BC_SEASON], TARGET_SHADE),
        _builtin(RULE_DEFAULT, "Otherwise open", [], TARGET_OPEN),
    )
}
DEFAULT_ORDER = [
    RULE_WIND,
    RULE_MASTER,
    RULE_OVERRIDE,
    RULE_MODE_MANUAL,
    RULE_MODE_SET,
    RULE_SUN,
    RULE_DEFAULT,
]
# Built-in rows that can't be removed
REQUIRED = {RULE_WIND}
# Where user rows go by default: just above the sun row
USER_ROWS_BEFORE = RULE_SUN


def default_rules() -> list[dict[str, Any]]:
    """The default list: works with zero edits."""
    return [copy.deepcopy(BUILTIN_RULES[i]) for i in DEFAULT_ORDER]


def new_rule_id() -> str:
    """A stable id for a user row."""
    return uuid.uuid4().hex[:8]


def builtin(rule: Mapping[str, Any]) -> str | None:
    """The built-in id of a row, or None for a user row."""
    return rule.get(RULE_BUILTIN)


def complete(rules: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """A stored controller list, with built-in rows refreshed from the code
    (their fixed parts) and wind protection always present."""
    if not rules:
        return default_rules()
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rule in rules:
        rule_id = rule.get(RULE_ID)
        if not rule_id or rule_id in seen:
            continue
        seen.add(rule_id)
        if (b := builtin(rule)) in BUILTIN_RULES:
            fixed = copy.deepcopy(BUILTIN_RULES[b])
            # A built-in row keeps its fixed condition; its name may change.
            fixed[RULE_NAME] = rule.get(RULE_NAME) or fixed[RULE_NAME]
            result.append(fixed)
        else:
            result.append(_user_row(rule))
    if RULE_WIND not in seen:
        result.insert(0, copy.deepcopy(BUILTIN_RULES[RULE_WIND]))
    return result


def _user_row(rule: Mapping[str, Any]) -> dict[str, Any]:
    row = {
        RULE_ID: rule[RULE_ID],
        RULE_NAME: rule.get(RULE_NAME) or "",
        RULE_BLIND_CONDITIONS: list(rule.get(RULE_BLIND_CONDITIONS) or []),
        RULE_CONDITIONS: list(rule.get(RULE_CONDITIONS) or []),
        RULE_TARGET: rule.get(RULE_TARGET, TARGET_HOLD),
    }
    for key in (RULE_WAIT, RULE_KEEP):
        if rule.get(key):
            row[key] = rule[key]
    for key in (RULE_WAIT_WHILE, RULE_KEEP_WHILE):
        if rule.get(key):
            row[key] = list(rule[key])
    if rule.get("shade_action"):
        row["shade_action"] = dict(rule["shade_action"])
    return row


def insert_index(rules: Sequence[Mapping[str, Any]], after: str | None) -> int:
    """Where a row inserted "after" a rule id goes.

    No anchor (or a missing one): just above the sun row, else above the
    final "otherwise open", else at the end.
    """
    ids = [r[RULE_ID] for r in rules]
    if after == "":  # explicitly at the top
        return 0
    if after in ids:
        return ids.index(after) + 1
    for anchor in (USER_ROWS_BEFORE, RULE_DEFAULT):
        if anchor in ids:
            return ids.index(anchor)
    return len(ids)


def blind_rules(
    controller_rules: Sequence[Mapping[str, Any]], blind: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """A blind's rule list: the controller's with the blind's differences.

    Differences refer to rule ids, so they survive reordering on the
    controller: removed rows, changed fields, extra rows inserted after a
    rule id, and "ignore shading season" (the sun row without the season).
    """
    removed = set(blind.get(CONF_RULES_REMOVED) or []) - REQUIRED
    changed: Mapping[str, Mapping[str, Any]] = blind.get(CONF_RULES_CHANGED) or {}
    rules = [
        copy.deepcopy(dict(r))
        for r in complete(controller_rules)
        if r[RULE_ID] not in removed
    ]
    for rule in rules:
        if (change := changed.get(rule[RULE_ID])) is None:
            continue
        fields = (RULE_NAME,) if builtin(rule) else CHANGEABLE
        if builtin(rule) == RULE_SUN:
            fields = (RULE_NAME, RULE_CONDITIONS, "shade_action")
        for key in fields:
            if key in change:
                rule[key] = copy.deepcopy(change[key])
    if blind.get(CONF_IGNORE_SEASON):
        for rule in rules:
            if builtin(rule) == RULE_SUN:
                rule[RULE_BLIND_CONDITIONS] = [
                    s for s in rule[RULE_BLIND_CONDITIONS] if s != BC_SEASON
                ]
    for extra in blind.get(CONF_RULES_ADDED) or []:
        if not extra.get(RULE_ID) or extra[RULE_ID] in {r[RULE_ID] for r in rules}:
            continue
        rules.insert(insert_index(rules, extra.get(RULE_AFTER)), _user_row(extra))
    return rules


def move(rules: list[dict[str, Any]], rule_id: str, step: int) -> list[dict[str, Any]]:
    """The list with one row moved up (-1) or down (+1)."""
    ids = [r[RULE_ID] for r in rules]
    if rule_id not in ids:
        return rules
    i = ids.index(rule_id)
    j = min(max(i + step, 0), len(rules) - 1)
    result = list(rules)
    result.insert(j, result.pop(i))
    return result


def _state(entity_id: str, state: str) -> dict[str, Any]:
    return {"condition": "state", "entity_id": entity_id, "state": state}


def _sun_below(elevation: float) -> dict[str, Any]:
    return {
        "condition": "numeric_state",
        "entity_id": "sun.sun",
        "attribute": "elevation",
        "below": elevation,
    }


NOBODY_HOME = "input_boolean.nobody_home"
WORKDAY = "binary_sensor.workday_sensor"

# Recipes: rows added with one click, then adapted (entity ids are
# examples). "after": where they go by default (None: above the sun row).
# The names here are the fallback: the config flow puts in the name in the
# user's language (selector.recipe_name in translations/), and the calendar
# event's title (selector.recipe_example).
CALENDAR = "calendar.blinds"
CALENDAR_EVENT = "Shade"
RECIPES: dict[str, dict[str, Any]] = {
    "evening_away": {
        RULE_NAME: "Evening, nobody home",
        RULE_CONDITIONS: [_sun_below(-6), _state(NOBODY_HOME, "on")],
        RULE_TARGET: TARGET_CLOSED,
    },
    "evening_home": {
        RULE_NAME: "Evening, someone home",
        RULE_CONDITIONS: [_sun_below(-6), _state(NOBODY_HOME, "off")],
        RULE_TARGET: TARGET_HOLD,
    },
    "morning_workday": {
        RULE_NAME: "Morning, workday",
        RULE_CONDITIONS: [
            _state(WORKDAY, "on"),
            {"condition": "time", "before": "input_datetime.wake_up_workday"},
        ],
        RULE_TARGET: TARGET_CLOSED,
    },
    "morning_weekend": {
        RULE_NAME: "Morning, weekend or holiday",
        RULE_CONDITIONS: [
            _state(WORKDAY, "off"),
            {"condition": "time", "before": "input_datetime.wake_up_weekend"},
        ],
        RULE_TARGET: TARGET_CLOSED,
    },
    "hot_morning": {
        RULE_NAME: "Hot morning",
        RULE_BLIND_CONDITIONS: [BC_SEASON],
        RULE_CONDITIONS: [
            {"condition": "time", "after": "05:30:00", "before": "09:00:00"}
        ],
        RULE_TARGET: TARGET_CLOSED,
    },
    "calendar": {
        RULE_NAME: "Calendar event running",
        RULE_CONDITIONS: [
            _state(CALENDAR, "on"),
            {
                "condition": "state",
                "entity_id": CALENDAR,
                "attribute": "message",
                "state": CALENDAR_EVENT,
            },
        ],
        RULE_TARGET: TARGET_SHADE,
    },
    "away_hot": {
        RULE_NAME: "Away and hot",
        RULE_BLIND_CONDITIONS: [BC_SHADE],
        RULE_CONDITIONS: [_state(NOBODY_HOME, "on")],
        RULE_TARGET: TARGET_CLOSED,
    },
    "door_lockout": {
        RULE_NAME: "Door lockout",
        RULE_CONDITIONS: [_state("binary_sensor.terrace_door", "on")],
        RULE_TARGET: TARGET_HOLD,
        RULE_AFTER: RULE_WIND,
    },
    "glare": {
        RULE_NAME: "Glare",
        RULE_BLIND_CONDITIONS: [BC_SHADE],
        RULE_CONDITIONS: [_state("media_player.tv", "on")],
        RULE_TARGET: TARGET_SHADE,
    },
    "tilt_by_time": {
        RULE_NAME: "Tilt by time",
        RULE_BLIND_CONDITIONS: [BC_SHADE],
        RULE_CONDITIONS: [{"condition": "time", "after": "15:00:00"}],
        RULE_TARGET: TARGET_SHADE,
        "shade_action": {"shade_action": "tilt", "shade_position": 0, "shade_tilt": 40},
    },
}


def recipe_row(
    recipe_id: str, name: str | None = None, calendar_event: str | None = None
) -> dict[str, Any]:
    """A new user row from a recipe (with a fresh id), optionally with its
    name and the calendar event's title in the user's language."""
    recipe = copy.deepcopy(RECIPES[recipe_id])
    if name:
        recipe[RULE_NAME] = name
    if calendar_event:
        for condition in recipe.get(RULE_CONDITIONS, []):
            if condition.get("state") == CALENDAR_EVENT:
                condition["state"] = calendar_event
    after = recipe.pop(RULE_AFTER, None)
    row = _user_row({RULE_ID: new_rule_id(), **recipe})
    if after is not None:
        row[RULE_AFTER] = after
    return row
