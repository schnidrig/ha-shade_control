"""The default list, merging blind differences, recipes."""

import pytest
import voluptuous as vol

from custom_components.shade_control.rules import (
    RECIPES,
    blind_rules,
    complete,
    default_rules,
    insert_index,
    move_to,
    recipe_row,
    upgrade_rule,
)
from custom_components.shade_control.schema import RULE_SCHEMA


def ids(rules):
    return [r["id"] for r in rules]


DEFAULT = [
    "wind",
    "rain",
    "master_off",
    "override",
    "mode_manual",
    "mode_set",
    "dry_after_rain",
    "awnings_blinds_only",
    "awnings_by_hand",
    "heat",
    "sun",
    "default",
]


def test_default_list() -> None:
    assert ids(default_rules()) == DEFAULT
    assert ids(complete(None)) == DEFAULT


def test_complete_keeps_every_row_as_stored() -> None:
    """Default rows are ordinary rows: changed, wind protection gone, an
    empty list stays empty."""
    stored = [
        {
            "id": "sun",
            "name": "Sonne",
            "blind_conditions": [],
            "target": "open",
        },
        {"id": "x", "name": "Mine", "conditions": [], "target": "mode"},
        {"id": "x", "name": "Duplicate"},
    ]
    rules = complete(stored)
    assert ids(rules) == ["sun", "x"]
    assert rules[0]["blind_conditions"] == []
    assert rules[0]["target"] == "open"
    assert "blind_delays" not in rules[0]
    assert rules[1]["target"] == "mode"
    assert complete([]) == []


def test_insert_index() -> None:
    rules = default_rules()
    assert insert_index(rules, None) == 9  # above the heat row
    assert insert_index(rules, "wind") == 1
    assert insert_index(rules, "") == 0
    assert insert_index(rules, "missing") == 9
    no_heat = [r for r in rules if r["id"] != "heat"]
    assert insert_index(no_heat, None) == 9  # above the sun row
    no_sun = [r for r in no_heat if r["id"] != "sun"]
    assert insert_index(no_sun, None) == 9  # above "otherwise open"


def test_blind_differences_survive_reordering() -> None:
    controller = default_rules()
    blind = {
        "rules_removed": ["master_off", "wind", "rain"],
        "rules_added": [
            {"id": "door", "after": "", "target": "hold"},
            {"id": "eve", "target": "closed"},
        ],
        "rules_changed": {
            "sun": {"name": "Sonne", "target": "open", "blind_delays": False},
            "default": {"name": "Offen"},
        },
    }
    rules = blind_rules(controller, blind)
    assert ids(rules) == [
        "door",
        "override",
        "mode_manual",
        "mode_set",
        "dry_after_rain",
        "awnings_blinds_only",
        "awnings_by_hand",
        "eve",
        "heat",
        "sun",
        "default",
    ]
    sun = rules[ids(rules).index("sun")]
    assert sun["blind_conditions"] == ["sun", "season"]
    assert sun["name"] == "Sonne"
    assert sun["target"] == "open"  # every field of every row can change
    assert sun["blind_delays"] is False
    before = ids(controller)
    reordered = move_to(controller, "heat", before[before.index("heat") - 6])
    rules = blind_rules(reordered, blind)
    # An unanchored extra row stays just above the heat row
    assert ids(rules) == [
        "door",
        "override",
        "eve",
        "heat",
        "mode_manual",
        "mode_set",
        "dry_after_rain",
        "awnings_blinds_only",
        "awnings_by_hand",
        "sun",
        "default",
    ]


def test_user_row_changes() -> None:
    controller = [*default_rules()]
    controller.insert(
        5, {"id": "u1", "name": "Evening", "conditions": [], "target": "closed"}
    )
    rules = blind_rules(
        controller, {"rules_changed": {"u1": {"target": "hold", "wait": 5}}}
    )
    row = rules[5]
    assert (row["target"], row["wait"]) == ("hold", 5)


def test_move_to() -> None:
    rules = default_rules()
    assert ids(move_to(rules, "wind", "")) == DEFAULT
    assert ids(move_to(rules, "wind", "wind")) == DEFAULT
    assert ids(move_to(rules, "default", "sun")) == DEFAULT
    assert ids(move_to(rules, "sun", "")) == ["sun", *DEFAULT[:10], "default"]
    assert ids(move_to(rules, "wind", "default")) == [*DEFAULT[1:], "wind"]
    assert ids(move_to(rules, "sun", "mode_set"))[6:8] == ["sun", "dry_after_rain"]
    assert move_to(rules, "missing", "") == rules
    assert move_to(rules, "sun", "missing") == rules


def test_recipes() -> None:
    for recipe_id in RECIPES:
        row = recipe_row(recipe_id)
        assert row["id"] and row["name"]
        assert row["target"] in ("open", "closed", "shade", "hold")
    # The lockout goes below the protection rows that the list has
    assert recipe_row("door_lockout")["after"] == "rain"
    no_rain = [r for r in default_rules() if r["id"] != "rain"]
    assert recipe_row("door_lockout", rules=no_rain)["after"] == "wind"
    assert "after" not in recipe_row("door_lockout", rules=[])
    assert recipe_row("door_lockout")["blind_conditions"] == ["window_open"]
    assert recipe_row("door_lockout")["conditions"] == []
    assert recipe_row("early_morning")["blind_conditions"] == ["hot"]
    assert recipe_row("early_morning")["id"] != recipe_row("early_morning")["id"]
    # Glare goes just below the heat row and waits the blind's delays
    assert recipe_row("glare")["after"] == "heat"
    assert recipe_row("glare")["blind_delays"] is True
    no_heat = [r for r in default_rules() if r["id"] != "heat"]
    assert "after" not in recipe_row("glare", rules=no_heat)
    # Night cooling only at night
    assert recipe_row("night_cooling")["conditions"][0]["below"] == 0


def test_default_modes_and_heat_rows() -> None:
    rules = {r["id"]: r for r in default_rules()}
    assert rules["mode_manual"]["modes"] == ["manual"]
    assert rules["mode_set"]["modes"] == ["open", "closed", "shade"]
    assert rules["mode_set"]["blind_conditions"] == []
    heat = rules["heat"]
    assert heat["blind_conditions"] == ["sun", "hot"]
    assert heat["target"] == "shade" and heat["blind_delays"]
    assert heat["shade_action"] == {
        "shade_action": "tilt",
        "shade_position": 0,
        "shade_tilt": 0,
        "awning_action": "open",
    }


def test_older_mode_conditions_become_modes() -> None:
    """mode_manual and mode_set, stored by earlier releases, are read as
    modes: in stored lists, extra rows and per-blind changes."""
    stored = [
        {"id": "a", "blind_conditions": ["mode_manual"], "target": "hold"},
        {"id": "b", "blind_conditions": ["sun", "mode_set"], "target": "mode"},
        # Both never applied: keeps the first one's meaning
        {"id": "c", "blind_conditions": ["mode_manual", "mode_set"]},
        {"id": "d", "blind_conditions": ["mode_set"], "modes": ["shade", "auto"]},
    ]
    rules = {r["id"]: r for r in complete(stored)}
    assert (rules["a"]["blind_conditions"], rules["a"]["modes"]) == ([], ["manual"])
    assert rules["b"]["blind_conditions"] == ["sun"]
    assert rules["b"]["modes"] == ["open", "closed", "shade"]
    assert rules["c"]["modes"] == ["manual"]
    assert rules["d"]["modes"] == ["shade"]
    assert upgrade_rule({"id": "e", "blind_conditions": ["wind"]}) == {
        "id": "e",
        "blind_conditions": ["wind"],
    }
    blind = {
        "rules_added": [{"id": "x", "blind_conditions": ["mode_manual"]}],
        "rules_changed": {"sun": {"blind_conditions": ["sun", "mode_set"]}},
    }
    rows = {r["id"]: r for r in blind_rules(default_rules(), blind)}
    assert rows["x"]["modes"] == ["manual"]
    assert rows["sun"]["blind_conditions"] == ["sun"]
    assert rows["sun"]["modes"] == ["open", "closed", "shade"]


def test_both_forms_of_a_fact_are_refused() -> None:
    with pytest.raises(vol.Invalid):
        RULE_SCHEMA({"id": "a", "blind_conditions": ["hot", "not_hot"]})
    with pytest.raises(vol.Invalid):
        RULE_SCHEMA({"id": "a", "blind_conditions": ["master_on", "master_off"]})
    row = RULE_SCHEMA({"id": "a", "blind_conditions": ["mode_set", "not_wind"]})
    assert row["blind_conditions"] == ["not_wind"]
    assert row["modes"] == ["open", "closed", "shade"]
