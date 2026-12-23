"""The rule list: the default list, blind conditions, recipes, and merging the
controller's list with a blind's differences.

A rule is a plain dict (stored in the config entry):

    id          stable id; per-blind differences refer to it
    name        shown in the trace and the options flow
    blind_conditions  checked on each blind's own sensors and state
                (const.BLIND_CONDITIONS), ANDed
    modes       the blind's mode is one of these (empty: any mode)
    conditions  Home Assistant conditions (the automation editor's), ANDed
    target      open / closed / shade / protected / hold / mode
    shade_action optional: the row's own shade action (see schema.py)
    wait, wait_while  minutes before it applies, only while these conditions
    keep, keep_while  minutes it keeps applying after its condition ends
    blind_delays  wait and keep are the blind's shade and open delay (with
                their enable sensors) instead of wait/keep

Every row, the default ones included, can be changed, moved and deleted.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
from typing import Any
import uuid

from .const import (
    ACTION_OPEN,
    ACTION_POSITION,
    ACTION_TILT,
    BC_AWNING,
    BC_COVER_NOT_OPEN,
    BC_DRYING,
    BC_HOT,
    BC_MASTER_OFF,
    BC_NOT_OCCUPIED,
    BC_NOT_SUN,
    BC_OCCUPIED,
    BC_OVERRIDE,
    BC_RAIN,
    BC_SEASON,
    BC_STRATEGY_BLINDS_ONLY,
    BC_STRATEGY_BY_HAND,
    BC_SUN,
    BC_WIND,
    BC_WINDOW_OPEN,
    CONF_AWNING_ACTION,
    CONF_AWNING_POSITION,
    CONF_RULES_ADDED,
    CONF_RULES_CHANGED,
    CONF_RULES_REMOVED,
    CONF_SHADE_ACTION,
    CONF_SHADE_POSITION,
    CONF_SHADE_TILT,
    LEGACY_MODE_CONDITIONS,
    MODE_CLOSED,
    MODE_MANUAL,
    MODE_OPEN,
    MODE_SHADE,
    MODES,
    RULE_AFTER,
    RULE_AWNINGS_BY_HAND,
    RULE_AWNINGS_IN,
    RULE_BLIND_CONDITIONS,
    RULE_BLIND_DELAYS,
    RULE_CONDITIONS,
    RULE_DEFAULT,
    RULE_DRY,
    RULE_HEAT,
    RULE_ID,
    RULE_KEEP,
    RULE_KEEP_UNTIL_RAISED,
    RULE_KEEP_WHILE,
    RULE_MASTER,
    RULE_MODE_MANUAL,
    RULE_MODE_SET,
    RULE_MODES,
    RULE_NAME,
    RULE_OVERRIDE,
    RULE_RAIN,
    RULE_SUN,
    RULE_TARGET,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    RULE_WIND,
    STRATEGIES,
    STRATEGY_AWNINGS_FIRST,
    STRATEGY_BLINDS_ONLY,
    STRATEGY_BOTH,
    STRATEGY_CONDITIONS,
    TARGET_CLOSED,
    TARGET_HOLD,
    TARGET_MODE,
    TARGET_OPEN,
    TARGET_PROTECTED,
    TARGET_SHADE,
    TARGET_SIMULATION,
)

# Fields a per-blind change may set
CHANGEABLE = (
    RULE_NAME,
    RULE_BLIND_CONDITIONS,
    RULE_MODES,
    RULE_CONDITIONS,
    RULE_TARGET,
    "shade_action",
    RULE_WAIT,
    RULE_WAIT_WHILE,
    RULE_KEEP,
    RULE_KEEP_WHILE,
    RULE_KEEP_UNTIL_RAISED,
    RULE_BLIND_DELAYS,
)


def _default(
    rule_id: str,
    name: str,
    blind_conditions: list[str],
    target: str,
    modes: list[str] | None = None,
) -> dict[str, Any]:
    row = {
        RULE_ID: rule_id,
        RULE_NAME: name,
        RULE_BLIND_CONDITIONS: blind_conditions,
        RULE_CONDITIONS: [],
        RULE_TARGET: target,
    }
    if modes:
        row[RULE_MODES] = modes
    return row


# Fully closed, slats too; awnings fully out
HEAT_ACTION: dict[str, Any] = {
    CONF_SHADE_ACTION: ACTION_TILT,
    CONF_SHADE_POSITION: 0,
    CONF_SHADE_TILT: 0,
    CONF_AWNING_ACTION: ACTION_OPEN,
}

DEFAULT_RULES: list[dict[str, Any]] = [
    _default(RULE_WIND, "Wind protection", [BC_WIND], TARGET_PROTECTED),
    _default(RULE_RAIN, "Rain protection", [BC_RAIN], TARGET_PROTECTED),
    _default(RULE_MASTER, "Master switch off", [BC_MASTER_OFF], TARGET_SIMULATION),
    _default(RULE_OVERRIDE, "Manual override", [BC_OVERRIDE], TARGET_HOLD),
    _default(RULE_MODE_MANUAL, "Mode is manual", [], TARGET_HOLD, [MODE_MANUAL]),
    _default(
        RULE_MODE_SET,
        "Mode is open, closed or shade",
        [],
        TARGET_MODE,
        [MODE_OPEN, MODE_CLOSED, MODE_SHADE],
    ),
    # Awnings only (never true for a blind), below a mode set by hand:
    # drying after rain (with the setting), then the awning strategy
    {
        **_default(RULE_DRY, "Dry after rain", [BC_DRYING], TARGET_SHADE),
        "shade_action": {CONF_AWNING_ACTION: ACTION_OPEN},
    },
    _default(
        RULE_AWNINGS_IN,
        "Awning strategy: blinds only",
        [BC_STRATEGY_BLINDS_ONLY],
        TARGET_OPEN,
    ),
    _default(
        RULE_AWNINGS_BY_HAND,
        "Awning strategy: awnings by hand",
        [BC_STRATEGY_BY_HAND],
        TARGET_HOLD,
    ),
    {
        **_default(RULE_HEAT, "Heat: close fully", [BC_SUN, BC_HOT], TARGET_SHADE),
        "shade_action": HEAT_ACTION,
        RULE_BLIND_DELAYS: True,
    },
    {
        **_default(RULE_SUN, "Sun: shade", [BC_SUN, BC_SEASON], TARGET_SHADE),
        RULE_BLIND_DELAYS: True,
    },
    _default(RULE_DEFAULT, "Otherwise open", [], TARGET_OPEN),
]
# Where new rows go by default: just above the heat row, else the sun row,
# else "otherwise open"
USER_ROWS_BEFORE = (RULE_HEAT, RULE_SUN, RULE_DEFAULT)


def default_rules() -> list[dict[str, Any]]:
    """The default list: works with zero edits."""
    return copy.deepcopy(DEFAULT_RULES)


# Auto, the awning strategy: the first strategy row that applies (rows
# like the rule list's, without waits and keeps; the target a strategy).
# None applies: awnings first.
DEFAULT_STRATEGY_ROWS: list[dict[str, Any]] = [
    _default("hot", "Hot season: both", [BC_HOT], STRATEGY_BOTH),
    _default(
        "away", "Nobody home: blinds only", [BC_NOT_OCCUPIED], STRATEGY_BLINDS_ONLY
    ),
    _default("otherwise", "Otherwise awnings first", [], STRATEGY_AWNINGS_FIRST),
]


def strategy_rows(rows: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """A stored strategy list, normalised; None (never edited) is the
    default list. Rows with an unknown strategy are left out, and the
    strategy conditions too (a strategy can't depend on itself)."""
    if rows is None:
        return copy.deepcopy(DEFAULT_STRATEGY_ROWS)
    result = []
    for index, row in enumerate(rows):
        if row.get(RULE_TARGET) not in STRATEGIES:
            continue
        result.append(
            {
                RULE_ID: str(row.get(RULE_ID) or index),
                RULE_NAME: row.get(RULE_NAME) or "",
                RULE_BLIND_CONDITIONS: [
                    c
                    for c in row.get(RULE_BLIND_CONDITIONS) or []
                    if c not in STRATEGY_CONDITIONS
                ],
                RULE_CONDITIONS: list(row.get(RULE_CONDITIONS) or []),
                RULE_TARGET: row[RULE_TARGET],
            }
        )
    return result


def new_rule_id() -> str:
    """A stable id for a new row."""
    return uuid.uuid4().hex[:8]


def complete(rules: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """A stored controller list, normalised; None (never edited) is the
    default list. An empty list stays empty."""
    if rules is None:
        return default_rules()
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rule in rules:
        rule_id = rule.get(RULE_ID)
        if not rule_id or rule_id in seen:
            continue
        seen.add(rule_id)
        result.append(_user_row(rule))
    return result


def upgrade_rule(rule: Any) -> Any:
    """A row (or a per-blind change) with the older mode blind conditions
    (mode_manual, mode_set) turned into modes; anything else as it is."""
    if not isinstance(rule, Mapping):
        return rule
    conditions = list(rule.get(RULE_BLIND_CONDITIONS) or [])
    legacy = [c for c in conditions if c in LEGACY_MODE_CONDITIONS]
    if not legacy:
        return rule
    modes = set(rule.get(RULE_MODES) or MODES)
    for condition in legacy:
        modes &= set(LEGACY_MODE_CONDITIONS[condition])
    if not modes:  # such a row never applied; keep the first one's meaning
        modes = set(LEGACY_MODE_CONDITIONS[legacy[0]])
    return {
        **rule,
        RULE_BLIND_CONDITIONS: [c for c in conditions if c not in legacy],
        RULE_MODES: [m for m in MODES if m in modes],
    }


def _user_row(rule: Mapping[str, Any]) -> dict[str, Any]:
    rule = upgrade_rule(rule)
    row = {
        RULE_ID: rule[RULE_ID],
        RULE_NAME: rule.get(RULE_NAME) or "",
        RULE_BLIND_CONDITIONS: list(rule.get(RULE_BLIND_CONDITIONS) or []),
        RULE_CONDITIONS: list(rule.get(RULE_CONDITIONS) or []),
        RULE_TARGET: rule.get(RULE_TARGET, TARGET_HOLD),
    }
    if rule.get(RULE_MODES):
        row[RULE_MODES] = list(rule[RULE_MODES])
    for key in (RULE_WAIT, RULE_KEEP):
        if rule.get(key):
            row[key] = rule[key]
    for key in (RULE_WAIT_WHILE, RULE_KEEP_WHILE):
        if rule.get(key):
            row[key] = list(rule[key])
    if rule.get("shade_action"):
        row["shade_action"] = dict(rule["shade_action"])
    if rule.get(RULE_KEEP_UNTIL_RAISED):
        row[RULE_KEEP_UNTIL_RAISED] = True
    if rule.get(RULE_BLIND_DELAYS):
        row[RULE_BLIND_DELAYS] = True
    return row


def insert_index(rules: Sequence[Mapping[str, Any]], after: str | None) -> int:
    """Where a row inserted "after" a rule id goes.

    No anchor (or a missing one): just above the heat row, else the sun
    row, else the "otherwise open" row, else at the end.
    """
    ids = [r[RULE_ID] for r in rules]
    if after == "":  # explicitly at the top
        return 0
    if after in ids:
        return ids.index(after) + 1
    for anchor in USER_ROWS_BEFORE:
        if anchor in ids:
            return ids.index(anchor)
    return len(ids)


def blind_rules(
    controller_rules: Sequence[Mapping[str, Any]], blind: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """A blind's rule list: the controller's with the blind's differences.

    Differences refer to rule ids, so they survive reordering on the
    controller: removed rows, changed fields, extra rows inserted after a
    rule id.
    """
    removed = set(blind.get(CONF_RULES_REMOVED) or [])
    changed: Mapping[str, Mapping[str, Any]] = blind.get(CONF_RULES_CHANGED) or {}
    rules = [
        copy.deepcopy(dict(r))
        for r in complete(controller_rules)
        if r[RULE_ID] not in removed
    ]
    for rule in rules:
        if (change := changed.get(rule[RULE_ID])) is None:
            continue
        change = upgrade_rule(change)
        for key in CHANGEABLE:
            if key in change:
                rule[key] = copy.deepcopy(change[key])
    for extra in blind.get(CONF_RULES_ADDED) or []:
        if not extra.get(RULE_ID) or extra[RULE_ID] in {r[RULE_ID] for r in rules}:
            continue
        rules.insert(insert_index(rules, extra.get(RULE_AFTER)), _user_row(extra))
    return rules


def move_to(
    rules: list[dict[str, Any]], rule_id: str, after: str
) -> list[dict[str, Any]]:
    """The list with one row moved to just after another ("": the top).
    After itself or a missing row: unchanged."""
    ids = [r[RULE_ID] for r in rules]
    if rule_id not in ids or after == rule_id or (after and after not in ids):
        return rules
    result = list(rules)
    row = result.pop(ids.index(rule_id))
    index = 0 if not after else [r[RULE_ID] for r in result].index(after) + 1
    result.insert(index, row)
    return result


def _state(entity_id: str, state: str) -> dict[str, Any]:
    return {"condition": "state", "entity_id": entity_id, "state": state}


def _night(until: str = "07:30:00") -> dict[str, Any]:
    """From dusk until a morning time or dawn, whichever is later."""
    return {
        "condition": "or",
        "conditions": [_sun_below(-6), {"condition": "time", "before": until}],
    }


# Someone home, as a Home Assistant condition (for "keep only while", which
# takes no blind conditions): people in the home zone
SOMEONE_HOME: dict[str, Any] = {
    "condition": "numeric_state",
    "entity_id": "zone.home",
    "above": 0,
}
# How long a latch lasts at most if a move up is never seen
LATCH_FALLBACK: dict[str, Any] = {"condition": "time", "before": "12:00:00"}


def _sun_below(elevation: float) -> dict[str, Any]:
    return {
        "condition": "numeric_state",
        "entity_id": "sun.sun",
        "attribute": "elevation",
        "below": elevation,
    }


WORKDAY = "binary_sensor.workday_sensor"

# Recipes: rows added with one click, then adapted (entity ids are
# examples). "after": where they go by default, the first of these rows the
# list has (none: the default place, above the heat row).
# The names here are the fallback: the config flow puts in the name in the
# user's language (selector.recipe_name in translations/), and the calendar
# event's title (selector.recipe_example).
CALENDAR = "calendar.blinds"
CALENDAR_EVENT = "Shade"
RECIPES: dict[str, dict[str, Any]] = {
    # The night, with and without people home: from dusk until 07:30 (or
    # dawn, if later). In heat an empty house keeps the slats open; at the
    # top, so it wins over the other rows of the night.
    "night_away_hot": {
        RULE_NAME: "Night, nobody home, hot season",
        RULE_BLIND_CONDITIONS: [BC_NOT_OCCUPIED, BC_HOT],
        RULE_CONDITIONS: [_night()],
        RULE_TARGET: TARGET_SHADE,
        "shade_action": {
            CONF_SHADE_ACTION: ACTION_TILT,
            CONF_SHADE_POSITION: 0,
            CONF_SHADE_TILT: 100,
            CONF_AWNING_ACTION: ACTION_POSITION,
            CONF_AWNING_POSITION: 0,
        },
        RULE_AFTER: (RULE_MODE_SET,),
    },
    "night_away": {
        RULE_NAME: "Night, nobody home",
        RULE_BLIND_CONDITIONS: [BC_NOT_OCCUPIED],
        RULE_CONDITIONS: [_night()],
        RULE_TARGET: TARGET_CLOSED,
    },
    "night_home": {
        RULE_NAME: "Night, someone home",
        RULE_BLIND_CONDITIONS: [BC_OCCUPIED],
        RULE_CONDITIONS: [_night()],
        RULE_TARGET: TARGET_HOLD,
    },
    # What's down at dawn (partly or fully) stays as it is until someone
    # raises it; moves during the night don't matter
    "keep_down_at_dawn": {
        RULE_NAME: "Down at dawn: keep until raised",
        RULE_BLIND_CONDITIONS: [BC_OCCUPIED, BC_COVER_NOT_OPEN],
        RULE_CONDITIONS: [_sun_below(-6)],
        RULE_TARGET: TARGET_HOLD,
        RULE_KEEP_UNTIL_RAISED: True,
        RULE_KEEP_WHILE: [SOMEONE_HOME, LATCH_FALLBACK],
    },
    # For bedrooms: dawn before 07:30 closes them fully, then they stay
    # closed until raised. Only the first minutes after dawn, so a blind
    # raised before 07:30 isn't closed again.
    "bedroom_dawn": {
        RULE_NAME: "Bedroom at dawn: close until raised",
        RULE_BLIND_CONDITIONS: [BC_OCCUPIED],
        RULE_CONDITIONS: [
            {
                "condition": "numeric_state",
                "entity_id": "sun.sun",
                "attribute": "elevation",
                "above": -6,
                "below": -4,
            },
            {"condition": "time", "before": "07:30:00"},
        ],
        RULE_TARGET: TARGET_CLOSED,
        RULE_KEEP_UNTIL_RAISED: True,
        RULE_KEEP_WHILE: [SOMEONE_HOME, LATCH_FALLBACK],
        RULE_AFTER: (RULE_MODE_SET,),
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
    # Summer sunrise is early: keep the rooms dark until people get up
    "early_morning": {
        RULE_NAME: "Early morning, hot season",
        RULE_BLIND_CONDITIONS: [BC_HOT],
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
    "heat_home": {
        RULE_NAME: "Heat, someone home",
        RULE_BLIND_CONDITIONS: [BC_SUN, BC_HOT, BC_OCCUPIED],
        RULE_TARGET: TARGET_SHADE,
        RULE_BLIND_DELAYS: True,
    },
    # Below the protection rows: a blind in front of an open door still
    # retracts in wind or rain.
    "door_lockout": {
        RULE_NAME: "Door lockout",
        RULE_BLIND_CONDITIONS: [BC_WINDOW_OPEN],
        RULE_TARGET: TARGET_HOLD,
        RULE_AFTER: (RULE_RAIN, RULE_WIND),
    },
    # Only at night: by day a window without sun may still let heat in
    "night_cooling": {
        RULE_NAME: "Night cooling",
        RULE_BLIND_CONDITIONS: [BC_HOT, BC_NOT_SUN, BC_WINDOW_OPEN],
        RULE_CONDITIONS: [_sun_below(0)],
        RULE_TARGET: TARGET_OPEN,
    },
    # Awnings only: in when sun_exposure says it isn't
    # needed (for a fixed shade position; following the extension comes in
    # by itself), and in when frosty (wet fabric freezes in the cassette).
    # Below the modes set by hand, above the strategy rows.
    "awning_not_needed": {
        RULE_NAME: "Awning not needed: in",
        RULE_BLIND_CONDITIONS: [BC_AWNING],
        RULE_CONDITIONS: [
            _state("binary_sensor.terrace_awning_clear_sky_awning_needed", "off")
        ],
        RULE_TARGET: TARGET_OPEN,
        RULE_AFTER: (RULE_MODE_SET,),
    },
    "awning_frost": {
        RULE_NAME: "Frost: awning in",
        RULE_BLIND_CONDITIONS: [BC_AWNING],
        RULE_CONDITIONS: [
            {
                "condition": "numeric_state",
                "entity_id": "sensor.outdoor_temperature",
                "below": 2,
            }
        ],
        RULE_TARGET: TARGET_OPEN,
        RULE_AFTER: (RULE_RAIN, RULE_WIND),
    },
    # Below the heat row (in heat the blind still closes fully), with the
    # blind's delays (passing clouds don't move it outside shading season)
    "glare": {
        RULE_NAME: "Glare",
        RULE_BLIND_CONDITIONS: [BC_SUN],
        RULE_CONDITIONS: [_state("media_player.tv", "on")],
        RULE_TARGET: TARGET_SHADE,
        RULE_BLIND_DELAYS: True,
        RULE_AFTER: (RULE_HEAT,),
    },
}


def recipe_row(
    recipe_id: str,
    name: str | None = None,
    calendar_event: str | None = None,
    rules: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """A new user row from a recipe (with a fresh id), optionally with its
    name and the calendar event's title in the user's language. rules: the
    list it goes into, for where it goes by default (None: unknown, the
    recipe's first choice)."""
    recipe = copy.deepcopy(RECIPES[recipe_id])
    if name:
        recipe[RULE_NAME] = name
    if calendar_event:
        for condition in recipe.get(RULE_CONDITIONS, []):
            if condition.get("state") == CALENDAR_EVENT:
                condition["state"] = calendar_event
    anchors = recipe.pop(RULE_AFTER, ())
    row = _user_row({RULE_ID: new_rule_id(), **recipe})
    if rules is None:
        after = anchors[0] if anchors else None
    else:
        ids = {r[RULE_ID] for r in rules}
        after = next((a for a in anchors if a in ids), None)
    if after is not None:
        row[RULE_AFTER] = after
    return row
