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


def _fields(result) -> set[str]:
    """The field names of a form, sections by name."""
    return {str(k) for k in result["data_schema"].schema}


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
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "cover": "cover.notilt",
            "kind": "blind",
            "shade_sensor": "binary_sensor.shade",
            "open_delay": 15,
            "ignore_season": True,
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
    assert r["step_id"] == "shade"
    assert _fields(r) == {"shade_choice", "manual_override"}
    choice = r["data_schema"].schema
    options = next(v for k, v in choice.items() if k == "shade_choice")
    assert "tilt" not in options.config["options"]  # no tilt support
    assert "position_open_limit" in options.config["options"]
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"shade_choice": "position", "manual_override": "minutes"}
    )
    # Only what the choices need: the lift position and the override minutes
    assert r["step_id"] == "values"
    assert _fields(r) == {"shade_position", "override"}
    override = r["data_schema"].schema["override"].schema.schema
    assert {str(k) for k in override} == {"override_minutes", "travel_time"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "shade_position": 20,
            "override": {"override_minutes": 30, "travel_time": 120},
        },
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    sub = next(
        s for s in entry.subentries.values() if s.data["cover"] == "cover.notilt"
    )
    data = dict(sub.data)
    # What was set is stored, also where it equals the controller's (open
    # delay, travel time); what was left empty follows the controller
    assert data["shade_action"] == "position" and data["shade_position"] == 20
    assert data["lift_mode"] == "fixed" and data["override_enabled"] is True
    assert data["override_end"] == "minutes" and data["override_minutes"] == 30
    assert data["open_delay"] == 15 and data["travel_time"] == 120
    for key in (
        "shade_delay",
        "shade_tilt",
        "tilt_mode",
        "slat_width",
        "lift_interval",
    ):
        assert key not in data, key
    assert data["rules_removed"] == ["master_off"]
    assert data["rules_added"][0]["name"] == "Door"
    await wait_idle(hass, entry)
    assert hass.states.get("select.notilt_mode") is not None

    # Reconfigure: open limit asks for its section; a bad rule gives an error
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    assert r["step_id"] == "reconfigure"
    basics = {
        "cover": "cover.notilt",
        "kind": "blind",
        "shade_delay": 0,
        "open_delay": 15,
        "ignore_season": False,
    }
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {**basics, "rules": {"rules_changed": ["nonsense"]}}
    )
    assert r["errors"] == {"base": "invalid_blind"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {**basics, "rules": {}}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {"shade_choice": "position_open_limit", "manual_override": "off"},
    )
    assert _fields(r) == {"open_limit"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "open_limit": {
                "open_limit_sensor": "sensor.limit",
                "lift_change": 5,
                "lift_interval": 5,
            }
        },
    )
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = dict(entry.subentries[sub.subentry_id].data)
    assert data["lift_mode"] == "open_limit"
    assert data["open_limit_sensor"] == "sensor.limit"
    assert data["lift_interval"] == 5
    assert data["override_enabled"] is False
    assert data["shade_position"] == 20  # kept, though not asked
    assert "rules_removed" not in data and data["ignore_season"] is False

    # Awning with favourite and override until the target changes: no values
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {**basics, "kind": "awning", "open_delay": 5, "rules": {}}
    )
    assert _fields(r) == {"awning_action", "manual_override"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"awning_action": "favourite", "manual_override": "off"}
    )
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["kind"] == "awning" and data["open_delay"] == 5
    assert data["awning_action"] == "favourite"


async def test_blind_follows_the_controller(hass: HomeAssistant, covers, setup) -> None:
    """Controller default and empty fields store nothing: the blind follows
    the controller, also when it changes later."""
    add_cover(hass, "cover.b")
    entry = await setup(
        {"shade_action": "position", "shade_position": 40, "open_delay": 20},
        [
            blind(
                "cover.b",
                shade_action="position",
                shade_position=10,
                open_delay=5,
                override_enabled=False,
            )
        ],
    )
    sub = next(iter(entry.subentries.values()))
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    # Only the blind's own value is filled in; the text names the controller's
    fields = {str(k): k for k in r["data_schema"].schema}
    assert fields["open_delay"].description == {"suggested_value": 5}
    assert fields["shade_delay"].description is None
    assert r["description_placeholders"]["open_delay_default"] == "20"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {"cover": "cover.b", "kind": "blind", "ignore_season": False, "rules": {}},
    )
    assert r["step_id"] == "shade"
    defaults = {str(k): k.default() for k in r["data_schema"].schema}
    assert defaults == {"shade_choice": "position", "manual_override": "off"}
    assert r["description_placeholders"]["shade_choice_default"] == "Position"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"shade_choice": "default", "manual_override": "default"}
    )
    # The controller's position action needs a position: own value shown
    assert r["step_id"] == "values"
    fields = {str(k): k for k in r["data_schema"].schema}
    assert fields["shade_position"].description == {"suggested_value": 10}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"override": {}}
    )
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = dict(entry.subentries[sub.subentry_id].data)
    for key in (
        "open_delay",
        "shade_action",
        "lift_mode",
        "shade_position",
        "override_enabled",
        "travel_time",
    ):
        assert key not in data, key

    # A later change of the controller applies to the blind
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "shade_position": 60, "open_delay": 30}
    )
    await hass.async_block_till_done()
    settings = next(iter(entry.runtime_data.blinds.values())).settings
    assert settings["shade_position"] == 60 and settings["open_delay"] == 30


async def test_blind_block_sun_values(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    sub = next(iter(entry.subentries.values()))
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "cover": "cover.b",
            "kind": "blind",
            "shade_delay": 0,
            "open_delay": 15,
            "ignore_season": False,
            "rules": {},
        },
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {"shade_choice": "tilt_block_sun", "manual_override": "target_change"},
    )
    assert _fields(r) == {"shade_position", "block_sun", "override"}
    values = {
        "shade_position": 0,
        "block_sun": {
            "profile_sensor": "sensor.profile",
            "slat_width": 80,
            "slat_spacing": 70,
            "tilt_calibration": "nonsense",
            "tilt_margin": 5,
            "retilt_change": 5,
            "retilt_interval": 10,
        },
        "override": {"travel_time": 120},
    }
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], values)
    assert r["errors"] == {"base": "invalid_blind"}
    values["block_sun"]["tilt_calibration"] = "0:100, 40:50, 80:0"
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], values)
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["shade_action"] == "tilt" and data["tilt_mode"] == "block_sun"
    assert data["tilt_calibration"] == [[0, 100], [40, 50], [80, 0]]
    assert data["profile_sensor"] == "sensor.profile"


async def test_options_shade_action_and_override(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await setup({}, [])
    fid = (await options(hass, entry))["flow_id"]
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "shade_action"}
    )
    assert _fields(r) == {"shade_choice", "awning_action"}
    r = await hass.config_entries.options.async_configure(
        fid, {"shade_choice": "tilt", "awning_action": "position"}
    )
    assert r["step_id"] == "shade_action_values"
    assert _fields(r) == {"shade_position", "shade_tilt", "awning_position"}
    r = await hass.config_entries.options.async_configure(
        fid, {"shade_position": 10, "shade_tilt": 40, "awning_position": 70}
    )
    assert r["step_id"] == "init"
    # Favourite and fully out need no values: straight back to the menu
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "shade_action"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"shade_choice": "favourite", "awning_action": "open"}
    )
    assert r["step_id"] == "init"
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "override"}
    )
    assert _fields(r) == {"manual_override"}
    r = await hass.config_entries.options.async_configure(
        fid, {"manual_override": "time"}
    )
    assert _fields(r) == {"override_time", "travel_time"}
    r = await hass.config_entries.options.async_configure(
        fid, {"override_time": "06:30:00", "travel_time": 90}
    )
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    opts = entry.options
    assert opts["shade_action"] == "favourite" and opts["shade_tilt"] == 40
    assert opts["awning_action"] == "open" and opts["awning_position"] == 70
    assert opts["override_end"] == "time" and opts["override_time"] == "06:30:00"
    assert opts["override_enabled"] is True and opts["travel_time"] == 90


async def test_validate_rules_messages(hass: HomeAssistant) -> None:
    import pytest
    import voluptuous as vol

    with pytest.raises(vol.Invalid, match="target"):
        await validate_rules(hass, [{"name": "x", "target": "explode"}])
    rules = await validate_rules(hass, {"name": "one", "target": "open"})
    assert rules[0]["id"] and rules[0]["name"] == "one"
