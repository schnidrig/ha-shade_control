"""The default list, merging blind differences, recipes."""

from custom_components.shade_control.rules import (
    RECIPES,
    blind_rules,
    complete,
    default_rules,
    insert_index,
    move,
    recipe_row,
)


def ids(rules):
    return [r["id"] for r in rules]


DEFAULT = [
    "wind",
    "master_off",
    "override",
    "mode_manual",
    "mode_set",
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
    assert insert_index(rules, None) == 5  # above the sun row
    assert insert_index(rules, "wind") == 1
    assert insert_index(rules, "") == 0
    assert insert_index(rules, "missing") == 5
    no_sun = [r for r in rules if r["id"] != "sun"]
    assert insert_index(no_sun, None) == 5  # above "otherwise open"


def test_blind_differences_survive_reordering() -> None:
    controller = default_rules()
    blind = {
        "rules_removed": ["master_off", "wind"],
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
        "eve",
        "sun",
        "default",
    ]
    sun = rules[ids(rules).index("sun")]
    assert sun["blind_conditions"] == ["shade", "season"]
    assert sun["name"] == "Sonne"
    assert sun["target"] == "open"  # every field of every row can change
    assert sun["blind_delays"] is False
    reordered = move(move(controller, "sun", -1), "sun", -1)
    rules = blind_rules(reordered, blind)
    # An unanchored extra row stays just above the sun row
    assert ids(rules) == [
        "door",
        "override",
        "eve",
        "sun",
        "mode_manual",
        "mode_set",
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


def test_move() -> None:
    rules = default_rules()
    assert ids(move(rules, "wind", -1)) == DEFAULT
    assert ids(move(rules, "default", 1)) == DEFAULT
    assert ids(move(rules, "sun", -1))[4:6] == ["sun", "mode_set"]
    assert move(rules, "missing", 1) == rules


def test_recipes() -> None:
    for recipe_id in RECIPES:
        row = recipe_row(recipe_id)
        assert row["id"] and row["name"]
        assert row["target"] in ("open", "closed", "shade", "hold")
    assert recipe_row("door_lockout")["after"] == "wind"
    assert recipe_row("hot_morning")["blind_conditions"] == ["season"]
    assert recipe_row("hot_morning")["id"] != recipe_row("hot_morning")["id"]
