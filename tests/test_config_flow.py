"""Config, options and blind subentry flows; registry-based suggestions."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shade_control.config_flow import suggest, validate_rules
from custom_components.shade_control.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .conftest import FEATURES_NO_TILT, add_cover, blind, wait_idle


def sun_exposure_window(hass, name: str, area_id: str | None = None):
    """sun_exposure's window entities, renamed so the ids say nothing; and
    its calendar, which shares the clear-sky sun's unique id."""
    reg = er.async_get(hass)
    out = {}
    for domain, suffix in (
        ("binary_sensor", "sunshine"),
        ("binary_sensor", "clear_sky_sun"),
        ("sensor", "profile_angle"),
        ("sensor", "clear_sky_open_limit"),
        ("calendar", "clear_sky_sun"),
    ):
        ent = reg.async_get_or_create(
            domain, "sun_exposure", f"sun_exposure_{name}_{suffix}"
        )
        if area_id:
            reg.async_update_entity(ent.entity_id, area_id=area_id)
        if domain != "calendar":
            out[suffix] = ent.entity_id
    return out


def named_cover(
    hass, name: str, area_id: str | None = None, device_class="blind"
) -> str:
    reg = er.async_get(hass)
    ent = reg.async_get_or_create(
        "cover", "demo", name.lower().replace(" ", "_") + "_2"
    )
    reg.async_update_entity(ent.entity_id, original_name=name, area_id=area_id)
    add_cover(hass, ent.entity_id, device_class=device_class, friendly_name=name)
    return ent.entity_id


async def test_suggest_from_sun_exposure_by_name(hass: HomeAssistant) -> None:
    cover = named_cover(hass, "Living Room")
    window = sun_exposure_window(hass, "Living Room")
    sun_exposure_window(hass, "Bedroom")
    s = suggest(hass, cover)
    assert s["kind"] == "blind"
    assert s["shade_sensor"] == window["sunshine"]
    assert s["open_delay_enable"] == window["clear_sky_sun"]
    assert s["open_delay_enable"].startswith("binary_sensor.")  # not the calendar
    assert s["profile_sensor"] == window["profile_angle"]
    assert s["open_limit_sensor"] == window["clear_sky_open_limit"]


async def test_suggest_skips_disabled_entities(hass: HomeAssistant) -> None:
    """A disabled sensor never has a value: it isn't suggested."""
    cover = named_cover(hass, "Living Room")
    window = sun_exposure_window(hass, "Living Room")
    er.async_get(hass).async_update_entity(
        window["profile_angle"], disabled_by=er.RegistryEntryDisabler.INTEGRATION
    )
    s = suggest(hass, cover)
    assert "profile_sensor" not in s
    assert s["open_limit_sensor"] == window["clear_sky_open_limit"]


@pytest.mark.parametrize(
    ("cover_name", "expected"),
    [
        ("Test Living Room", "Living Room"),  # a prefix
        ("Living Room Awning", "Living Room"),  # the longest name inside it
        ("Kitchen", None),  # no window
    ],
)
async def test_suggest_window_named_inside_the_cover(
    hass: HomeAssistant, cover_name: str, expected: str | None
) -> None:
    """Without an exact match, the window whose name is part of the cover's."""
    cover = named_cover(hass, cover_name)
    windows = {n: sun_exposure_window(hass, n) for n in ("Living Room", "Room")}
    s = suggest(hass, cover)
    if expected is None:
        assert "shade_sensor" not in s
    else:
        assert s["shade_sensor"] == windows[expected]["sunshine"]


async def test_suggest_ambiguous_names_match_nothing(hass: HomeAssistant) -> None:
    """Two windows of the same length inside the cover's name: no guess."""
    cover = named_cover(hass, "East West Blind")
    sun_exposure_window(hass, "East")
    sun_exposure_window(hass, "West")
    assert "shade_sensor" not in suggest(hass, cover)


async def test_suggest_by_area_and_kind(hass: HomeAssistant) -> None:
    area = ar.async_get(hass).async_create("Dining Room")
    cover = named_cover(hass, "Dining Room Awning", area.id, device_class="awning")
    window = sun_exposure_window(hass, "Dining", area.id)
    s = suggest(hass, cover)
    assert s["kind"] == "awning"
    assert s["shade_sensor"] == window["sunshine"]


async def test_suggest_without_sun_exposure(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain="test")
    entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("test", "x")}, name="Living Room"
    )
    sensor = er.async_get(hass).async_get_or_create(
        "binary_sensor", "test", "lux", device_id=device.id
    )
    cover = named_cover(hass, "Living Room")
    assert suggest(hass, cover)["shade_sensor"] == sensor.entity_id
    assert "shade_sensor" not in suggest(hass, named_cover(hass, "Bad"))


async def test_config_flow_bulk_add(hass: HomeAssistant, covers) -> None:
    c1 = named_cover(hass, "Living Room")
    c2 = named_cover(hass, "Sitzplatz", device_class="awning")
    window = sun_exposure_window(hass, "Living Room")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"covers": [c1, c2], "season_threshold": 17}
    )
    assert result["step_id"] == "confirm_blinds"
    assert window["sunshine"] in result["description_placeholders"]["matches"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"use_suggestions": True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    subs = {s.data["cover"]: s for s in entry.subentries.values()}
    assert subs[c1].data["shade_sensor"] == window["sunshine"]
    assert subs[c2].data["kind"] == "awning"
    assert subs[c1].title == "Living Room"
    assert entry.options["season_threshold"] == 17
    # Single entry
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT


async def options(hass, entry):
    return await hass.config_entries.options.async_init(entry.entry_id)


async def test_preview_follows_the_unsaved_list(
    hass: HomeAssistant, covers, setup
) -> None:
    """The preview shows what the blinds decided for the saved list, and
    what they would decide for the list being edited, before saving."""
    add_cover(hass, "cover.b")
    hass.states.async_set("input_boolean.nobody_home", "on")
    entry = await setup({}, [blind("cover.b", title="B")])
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"next_step_id": "rules"})
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_add"}
    )
    preview = r["description_placeholders"]["preview"]
    assert preview.startswith("With the current states:")
    assert "- B: rule 7 (Otherwise open) → Open" in preview

    # Add a row, not saved yet: the preview already counts it
    await hass.config_entries.options.async_configure(
        fid,
        {
            "name": "Away",
            "conditions": [
                {
                    "condition": "state",
                    "entity_id": "input_boolean.nobody_home",
                    "state": "on",
                }
            ],
            "target": "closed",
            "shade_action_section": {},
            "after": "mode_set",
        },
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_pick_edit"}
    )
    preview = r["description_placeholders"]["preview"]
    assert "unsaved changes" in preview
    assert "- B: rule 6 (Away) → Closed" in preview
    # Nothing was sent: it's only a preview
    assert ("close_cover", "cover.b") not in covers.simple()


async def test_options_menu_and_rules(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    flow = await options(hass, entry)
    fid = flow["flow_id"]
    assert flow["type"] is FlowResultType.MENU
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "settings"}
    )
    r = await hass.config_entries.options.async_configure(
        fid,
        {
            "season_threshold": 18,
            "season_hysteresis": 1,
            "wind_hold": 5,
            "shade_delay": 1,
            "open_delay": 20,
            "command_gap": 1.5,
        },
    )
    assert r["type"] is FlowResultType.MENU
    # Add a recipe row
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rules"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_recipe"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"recipe": "evening_away"}
    )
    assert r["step_id"] == "rule_form"
    assert "Otherwise open" in r["description_placeholders"]["rules"]
    assert "B:" in r["description_placeholders"]["preview"]
    r = await hass.config_entries.options.async_configure(
        fid,
        {
            "name": "Evening",
            "conditions": [
                {
                    "condition": "state",
                    "entity_id": "input_boolean.nobody_home",
                    "state": "on",
                }
            ],
            "target": "closed",
            "shade_action_section": {"own_shade_action": False},
            "after": "mode_set",
        },
    )
    assert r["step_id"] == "rules"
    # An invalid condition: a readable error
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_add"}
    )
    r = await hass.config_entries.options.async_configure(
        fid,
        {
            "name": "Bad",
            "conditions": [
                {
                    "condition": "device",
                    "device_id": "nope",
                    "domain": "light",
                    "type": "is_on",
                    "entity_id": "light.x",
                }
            ],
            "target": "closed",
            "shade_action_section": {},
            "after": "",
        },
    )
    assert r["errors"] == {"base": "invalid_rule"}
    assert r["description_placeholders"]["error"]
    r = await hass.config_entries.options.async_configure(
        fid,
        {
            "name": "Good",
            "target": "hold",
            "shade_action_section": {
                "own_shade_action": True,
                "shade_action": "position",
                "shade_position": 30,
            },
            "after": "",
        },
    )
    assert r["step_id"] == "rules"
    # Move the sun row up, delete the good row
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_move"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"rule": "sun", "direction": "up"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_init" if False else "init"}
    )
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    rules = entry.options["rules"]
    names = [r["name"] for r in rules]
    assert names[0] == "Good"
    assert rules[0]["shade_action"]["shade_position"] == 30
    assert names.index("Sun") == names.index("Evening") - 1
    assert entry.options["open_delay"] == 20
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target") is not None  # reloaded fine


async def test_options_yaml_and_builtin_edit(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"next_step_id": "rules"})
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_yaml"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"rules_yaml": [{"name": "x", "conditions": [{"condition": "nope"}]}]}
    )
    assert r["errors"] == {"rules_yaml": "invalid_rule"}
    r = await hass.config_entries.options.async_configure(
        fid,
        {
            "rules_yaml": [
                {"id": "sun", "builtin": "sun", "name": "Sonne"},
                {
                    "name": "Mine",
                    "target": "closed",
                    "conditions": [{"condition": "time", "after": "22:00"}],
                },
            ]
        },
    )
    assert r["step_id"] == "rules"
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_pick_edit"}
    )
    r = await hass.config_entries.options.async_configure(fid, {"rule": "sun"})
    assert list(r["data_schema"].schema) == ["name"]  # a built-in: only the name
    r = await hass.config_entries.options.async_configure(fid, {"name": "Die Sonne"})
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_delete"}
    )
    choices = r["data_schema"].schema["rule"].config["options"]
    assert "wind" not in [o["value"] for o in choices]  # can't be deleted
    r = await hass.config_entries.options.async_configure(
        fid, {"rule": choices[-1]["value"]}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_yaml"}
    )
    r = await hass.config_entries.options.async_configure(
        fid,
        {
            "rules_yaml": [
                {"id": "sun", "builtin": "sun", "name": "Die Sonne"},
                {
                    "name": "Mine",
                    "target": "closed",
                    "conditions": [{"condition": "time", "after": "22:00"}],
                },
            ]
        },
    )
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "init"})
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    rules = entry.options["rules"]
    assert [r["id"] for r in rules][:2] == ["wind", "sun"]
    assert rules[1]["name"] == "Die Sonne"
    assert rules[2]["conditions"][0]["after"] == "22:00"


async def test_options_add_blinds(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.c")
    entry = await setup({}, [blind("cover.b")])
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "add_blinds"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"covers": ["cover.b", "cover.c"]}
    )
    assert r["step_id"] == "confirm_blinds"
    assert "cover.b" not in r["description_placeholders"]["matches"]
    r = await hass.config_entries.options.async_configure(
        fid, {"use_suggestions": True}
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert sorted(s.data["cover"] for s in entry.subentries.values()) == [
        "cover.b",
        "cover.c",
    ]
    await wait_idle(hass, entry)
    assert hass.states.get("select.c_mode") is not None


async def test_blind_subentry_add_and_reconfigure(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.notilt", features=FEATURES_NO_TILT)
    hass.states.async_set("binary_sensor.shade", "off")
    entry = await setup({"open_delay": 15}, [blind("cover.b")])
    r = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "blind"), context={"source": SOURCE_USER}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"cover": "cover.b"}
    )
    assert r["errors"] == {"cover": "already_configured"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"cover": "cover.notilt"}
    )
    assert r["step_id"] == "details"
    overrides = r["data_schema"].schema["overrides"].schema.schema
    action = next(v for k, v in overrides.items() if k == "shade_action")
    assert "tilt" not in action.config["options"]  # no tilt support
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "cover": "cover.notilt",
            "kind": "blind",
            "shade_sensor": "binary_sensor.shade",
            "ignore_season": True,
            "overrides": {
                "shade_action": "position",
                "shade_position": 20,
                "shade_tilt": 50,
                "tilt_mode": "fixed",
                "lift_mode": "fixed",
                "awning_action": "open",
                "awning_position": 50,
                "shade_delay": 0,
                "open_delay": 15,
                "override_enabled": True,
                "override_end": "target_change",
                "override_minutes": 60,
                "override_time": "07:00:00",
                "travel_time": 120,
            },
            "block_sun": {
                "slat_width": 80,
                "slat_spacing": 70,
                "tilt_calibration": "0:100, 75:0",
                "tilt_margin": 5,
                "retilt_change": 5,
                "retilt_interval": 10,
            },
            "open_limit": {"raise_delay": 10, "lift_change": 5, "lift_interval": 10},
            "rules": {
                "rules_removed": ["master_off"],
                "rules_added": [
                    {
                        "name": "Door",
                        "target": "hold",
                        "after": "wind",
                        "conditions": [
                            {
                                "condition": "state",
                                "entity_id": "binary_sensor.door",
                                "state": "on",
                            }
                        ],
                    }
                ],
            },
        },
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    sub = next(
        s for s in entry.subentries.values() if s.data["cover"] == "cover.notilt"
    )
    data = dict(sub.data)
    # Only differences from the controller are stored
    assert data["shade_action"] == "position" and data["shade_position"] == 20
    for key in (
        "open_delay",
        "shade_tilt",
        "override_enabled",
        "slat_width",
        "raise_delay",
    ):
        assert key not in data, key
    assert data["rules_removed"] == ["master_off"]
    assert data["rules_added"][0]["name"] == "Door"
    await wait_idle(hass, entry)
    assert hass.states.get("select.notilt_mode") is not None

    # Reconfigure: a bad calibration gives a readable error
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    assert r["step_id"] == "reconfigure"
    sections = {"overrides": {}, "block_sun": {}, "open_limit": {}, "rules": {}}
    bad = {
        "cover": "cover.notilt",
        "kind": "blind",
        **sections,
        "block_sun": {"tilt_calibration": "nonsense"},
    }
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], bad)
    assert r["errors"] == {"base": "invalid_blind"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "cover": "cover.notilt",
            "kind": "awning",
            **sections,
            "overrides": {"open_delay": 5},
        },
    )
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    sub = entry.subentries[sub.subentry_id]
    assert sub.data["kind"] == "awning" and sub.data["open_delay"] == 5


async def test_validate_rules_messages(hass: HomeAssistant) -> None:
    import pytest
    import voluptuous as vol

    with pytest.raises(vol.Invalid, match="target"):
        await validate_rules(hass, [{"name": "x", "target": "explode"}])
    rules = await validate_rules(hass, {"name": "one", "target": "open"})
    assert rules[0]["id"] and rules[0]["name"] == "one"
