"""Config, options and blind subentry flows; registry-based suggestions."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shade_control.config_flow import suggest, validate_rules
from custom_components.shade_control.const import DOMAIN
from custom_components.shade_control.rules import default_rules
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .conftest import FEATURES_NO_TILT, add_cover, blind, form_fields, nest, wait_idle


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
    assert s["sun_sensor"] == window["sunshine"]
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
        assert "sun_sensor" not in s
    else:
        assert s["sun_sensor"] == windows[expected]["sunshine"]


async def test_suggest_ambiguous_names_match_nothing(hass: HomeAssistant) -> None:
    """Two windows of the same length inside the cover's name: no guess."""
    cover = named_cover(hass, "East West Blind")
    sun_exposure_window(hass, "East")
    sun_exposure_window(hass, "West")
    assert "sun_sensor" not in suggest(hass, cover)


async def test_suggest_by_area_and_kind(hass: HomeAssistant) -> None:
    area = ar.async_get(hass).async_create("Dining Room")
    cover = named_cover(hass, "Dining Room Awning", area.id, device_class="awning")
    window = sun_exposure_window(hass, "Dining", area.id)
    s = suggest(hass, cover)
    assert s["kind"] == "awning"
    assert s["sun_sensor"] == window["sunshine"]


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
    assert suggest(hass, cover)["sun_sensor"] == sensor.entity_id
    assert "sun_sensor" not in suggest(hass, named_cover(hass, "Bad"))


async def test_config_flow_bulk_add(hass: HomeAssistant, covers) -> None:
    c1 = named_cover(hass, "Living Room")
    c2 = named_cover(hass, "Sitzplatz", device_class="awning")
    window = sun_exposure_window(hass, "Living Room")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], nest(result, {"covers": [c1, c2], "season_threshold": 17})
    )
    assert result["step_id"] == "confirm_blinds"
    assert window["sunshine"] in result["description_placeholders"]["matches"]
    # Hiding the originals is a choice, off by default
    hide = next(k for k in result["data_schema"].schema if str(k) == "hide_original")
    assert hide.default() is False
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        nest(result, {"use_suggestions": True, "hide_original": True}),
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    # A new entry is current: no migration, so shade means close
    assert entry.minor_version == 2 and "shade_action" not in entry.options
    subs = {s.title: s for s in entry.subentries.values()}
    # Asked to hide the originals: renamed, and the blind follows
    assert subs["Living Room"].data["hide_original"] is True
    assert subs["Living Room"].data["cover"] == f"{c1}_raw"
    assert subs["Living Room"].unique_id == f"{c1}_raw"
    reg = er.async_get(hass)
    assert reg.async_get(c1).platform == DOMAIN  # the paced cover took its ID
    assert reg.async_get(f"{c1}_raw").hidden_by is er.RegistryEntryHider.INTEGRATION
    assert subs["Living Room"].data["sun_sensor"] == window["sunshine"]
    assert subs["Sitzplatz"].data["kind"] == "awning"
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
    assert preview.startswith("With the sensors and entities as they are now,")
    assert "- B: rule 11 (Otherwise open) → Open" in preview

    # Add a row, not saved yet: the preview already counts it
    await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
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
        ),
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_pick_edit"}
    )
    preview = r["description_placeholders"]["preview"]
    assert "unsaved changes" in preview
    assert "- B: rule 7 (Away) → Closed" in preview
    # Nothing was sent: it's only a preview
    assert ("close_cover", "cover.b") not in covers.simple()


async def test_preview_marks_a_simulation(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b", title="B")])
    entry.runtime_data.set_master(False)
    await hass.async_block_till_done()
    fid = (await options(hass, entry))["flow_id"]
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rules"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_add"}
    )
    preview = r["description_placeholders"]["preview"]
    assert "- B: rule 11 (Otherwise open) → Open (simulation)" in preview


async def test_preview_numbers_rows_as_the_controller_list(
    hass: HomeAssistant, covers, setup
) -> None:
    """A blind's differences count, but rows keep the numbers of the list
    shown; a blind's own and changed rows are marked."""
    for name in ("a", "b", "c"):
        add_cover(hass, f"cover.{name}")
    entry = await setup(
        {},
        [
            # Leaves out a row above the winner: still the controller's 9
            blind("cover.a", title="A", rules_removed=["master_off"]),
            blind(
                "cover.b",
                title="B",
                rules_changed={"default": {"name": "Open (B)", "target": "closed"}},
            ),
            blind(
                "cover.c",
                title="C",
                rules_added=[{"id": "mine", "name": "Mine", "target": "closed"}],
            ),
        ],
    )
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"next_step_id": "rules"})
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_add"}
    )
    lines = r["description_placeholders"]["preview"].splitlines()[1:]
    assert lines == [
        "- A: rule 11 (Otherwise open) → Open",
        "- B: rule 11 (Open (B), changed for this blind) → Closed",
        "- C: this blind's own row (Mine) → Closed",
    ]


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
        nest(
            r,
            {
                "season_section": {"season_threshold": 18, "season_hysteresis": 1},
                "hot_section": {},
                "wind_section": {"wind_hold": 5},
                "rain_section": {},
                "occupancy_section": {},
                "delay_section": {"shade_delay": 1, "open_delay": 20},
                "command_section": {"command_gap": 1.5},
            },
        ),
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
        fid, nest(r, {"recipe": "night_away"})
    )
    assert r["step_id"] == "rule_form"
    assert "Otherwise open" in r["description_placeholders"]["rules"]
    # A row with its own shade action says so; the others show the target
    text = r["description_placeholders"]["rules"]
    assert (
        "Heat: close fully → Shade "
        "(own action: lift 0 %, tilt 0 %; awnings: Fully out)" in text
    )
    assert text.splitlines()[-2].endswith("Sun: shade → Shade")
    # One numbered list: "- 3. …" would show every row as 1 in the frontend
    lines = r["description_placeholders"]["rules"].splitlines()
    assert [line.split(".")[0] for line in lines] == [
        str(i + 1) for i in range(len(lines))
    ]
    assert "B:" in r["description_placeholders"]["preview"]
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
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
        ),
    )
    assert r["step_id"] == "rules"
    # An invalid condition: a readable error
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_add"}
    )
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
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
                "after": "__top__",
            },
        ),
    )
    assert r["errors"] == {"base": "invalid_rule"}
    assert r["description_placeholders"]["error"]
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
            {
                "name": "Good",
                "target": "hold",
                "shade_action_section": {
                    "own_shade_action": True,
                    "shade_action": "position",
                    "shade_position": 30,
                },
                "after": "__top__",
            },
        ),
    )
    assert r["step_id"] == "rules"
    # Move the sun row up, delete the good row
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_move"}
    )
    places = r["data_schema"].schema["to"].config["options"]
    evening = next(o["value"] for o in places if "Evening" in o["label"])
    # The frontend can't select an empty value
    assert places[0] == {"value": "__top__", "label": "At the top"}
    assert all(o["value"] for o in places)
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"rule": "sun", "to": evening})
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
    # Evening went above the heat row; the sun row moved above the heat row
    assert names.index("Sun: shade") == names.index("Evening") + 1
    assert entry.options["open_delay"] == 20
    assert entry.options["season_threshold"] == 18
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target") is not None  # reloaded fine


async def test_options_yaml_and_default_rows_editable(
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
        fid,
        nest(r, {"rules_yaml": [{"name": "x", "conditions": [{"condition": "nope"}]}]}),
    )
    assert r["errors"] == {"rules_yaml": "invalid_rule"}
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
            {
                "rules_yaml": [
                    {"id": "sun", "name": "Sonne", "blind_delays": True},
                    {
                        "name": "Mine",
                        "target": "closed",
                        "conditions": [{"condition": "time", "after": "22:00"}],
                    },
                ]
            },
        ),
    )
    assert r["step_id"] == "rules"
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_pick_edit"}
    )
    r = await hass.config_entries.options.async_configure(fid, nest(r, {"rule": "sun"}))
    # A default row has the full form, like any other
    assert "blind_conditions" in form_fields(r) and "target" in form_fields(r)
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
            {
                "name": "Die Sonne",
                "blind_conditions": ["sun"],
                "target": "mode",
                "blind_delays": False,
                "wait": 3,
                "shade_action_section": {"own_shade_action": False},
            },
        ),
    )
    assert r["step_id"] == "rules"
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_delete"}
    )
    r = await hass.config_entries.options.async_configure(fid, nest(r, {"rule": "sun"}))
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "init"})
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    # Wind protection was left out of the YAML and stays out
    assert [r["name"] for r in entry.options["rules"]] == ["Mine"]

    # Everything deleted: the list stays empty (no default list again)
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"next_step_id": "rules"})
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_delete"}
    )
    rule_id = r["data_schema"].schema["rule"].config["options"][0]["value"]
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"rule": rule_id})
    )
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "init"})
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    assert entry.options["rules"] == []
    assert entry.runtime_data.rules == []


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
    hide = next(k for k in r["data_schema"].schema if str(k) == "hide_original")
    assert hide.default() is False
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"use_suggestions": True})
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert sorted(s.data["cover"] for s in entry.subentries.values()) == [
        "cover.b",
        "cover.c",
    ]
    # Not asked to: nothing hidden
    assert not any(s.data.get("hide_original") for s in entry.subentries.values())
    await wait_idle(hass, entry)
    assert hass.states.get("select.c_mode") is not None


async def _save_blind(hass: HomeAssistant, r):
    """From the blind's rule menu: save."""
    assert r["type"] is FlowResultType.MENU and r["step_id"] == "rules"
    return await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "save"}
    )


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
        r["flow_id"], nest(r, {"cover": "cover.b"})
    )
    assert r["errors"] == {"cover": "already_configured"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"cover": "cover.notilt"})
    )
    assert r["step_id"] == "details"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "cover": "cover.notilt",
                "kind": "blind",
                "sun_sensor": "binary_sensor.shade",
                "open_delay": 15,
                "ignore_season": True,
            },
        ),
    )
    assert r["step_id"] == "shade"
    assert _fields(r) == {"shade_choice", "manual_override"}
    choice = r["data_schema"].schema
    options = next(v for k, v in choice.items() if k == "shade_choice")
    assert "tilt" not in options.config["options"]  # no tilt support
    assert "position_open_limit" in options.config["options"]
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {"shade_choice": "position", "manual_override": "minutes"}),
    )
    # Only what the choices need: the lift position and the override minutes
    assert r["step_id"] == "values"
    assert _fields(r) == {"shade_position", "override"}
    override = r["data_schema"].schema["override"].schema.schema
    assert {str(k) for k in override} == {
        "override_minutes",
        "override_min_move",
        "override_min_tilt",
        "travel_time",
    }
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "shade_position": 20,
                "override": {"override_minutes": 30, "travel_time": 120},
            },
        ),
    )
    # The rules, in dialogs: leave out a row, add one for this blind only
    assert r["step_id"] == "rules"
    assert "rule_reset" not in r["menu_options"]  # nothing to reset yet
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_leave_out"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rules_removed": ["master_off"]})
    )
    assert "Left out: Master switch off" in r["description_placeholders"]["rules"]
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_add"}
    )
    assert r["step_id"] == "rule_form" and "after" in form_fields(r)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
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
                "shade_action_section": {},
            },
        ),
    )
    assert "2. Door → Hold (this blind only)" in r["description_placeholders"]["rules"]
    r = await _save_blind(hass, r)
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
        r["flow_id"], nest(r, basics)
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {"shade_choice": "position_open_limit", "manual_override": "off"}),
    )
    assert _fields(r) == {"open_limit"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "open_limit": {
                    "open_limit_sensor": "sensor.limit",
                    "lift_change": 5,
                    "lift_interval": 5,
                }
            },
        ),
    )
    # The differences as YAML: a bad one gives an error; empty clears them
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_yaml"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rules_changed": ["nonsense"]})
    )
    assert r["errors"] == {"base": "invalid_blind"}
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], nest(r, {}))
    r = await _save_blind(hass, r)
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = dict(entry.subentries[sub.subentry_id].data)
    assert data["lift_mode"] == "open_limit"
    assert data["open_limit_sensor"] == "sensor.limit"
    assert data["lift_interval"] == 5
    assert data["override_enabled"] is False
    assert data["shade_position"] == 20  # kept, though not asked
    assert "rules_removed" not in data and "rules_added" not in data
    assert data["ignore_season"] is False

    # Awning with favourite and override until the target changes: only the
    # awning's own settings
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {**basics, "kind": "awning", "open_delay": 5})
    )
    assert _fields(r) == {"awning_action", "manual_override"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"awning_action": "favourite", "manual_override": "off"})
    )
    assert r["step_id"] == "values"
    assert set(r["data_schema"].schema) == {"awning_section"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"awning_section": {}}
    )
    r = await _save_blind(hass, r)
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["kind"] == "awning" and data["open_delay"] == 5
    assert data["awning_action"] == "favourite"


async def test_blind_rule_dialogs(hass: HomeAssistant, covers, setup) -> None:
    """A blind's rows in dialogs: an edited controller row becomes its own
    version (until reset), extra rows can be edited and deleted, and the
    preview shows what this blind would get."""
    add_cover(hass, "cover.b")
    entry = await setup(
        {"open_delay": 15},
        [blind("cover.b", rules_added=[{"id": "x1", "name": "X", "target": "hold"}])],
    )
    sub = next(iter(entry.subentries.values()))

    async def to_menu():
        r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"],
            nest(r, {"cover": "cover.b", "kind": "blind", "ignore_season": False}),
        )
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"],
            nest(r, {"shade_choice": "default", "manual_override": "default"}),
        )
        return await hass.config_entries.subentries.async_configure(
            r["flow_id"], nest(r, {"override": {}})
        )

    r = await to_menu()
    preview = r["description_placeholders"]["preview"]
    assert preview.startswith("With the sensors and entities as they are now, this")
    assert "rule 8 (X) → Hold" in preview  # the extra row, above the heat row
    # Edit the controller's "Otherwise open": the blind's own version
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_pick_edit"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rule": "default"})
    )
    assert r["step_id"] == "rule_form" and "after" not in form_fields(r)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r, {"name": "Closed here", "target": "closed", "shade_action_section": {}}
        ),
    )
    assert (
        "12. Closed here → Closed (own version)"
        in (r["description_placeholders"]["rules"])
    )
    assert "unsaved" in r["description_placeholders"]["preview"]
    # Edit the extra row: it can be placed elsewhere
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_pick_edit"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rule": "x1"})
    )
    assert "after" in form_fields(r)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "name": "X2",
                "target": "open",
                "after": "__top__",
                "shade_action_section": {},
            },
        ),
    )
    assert r["description_placeholders"]["rules"].startswith(
        "1. X2 → Open (this blind only)"
    )
    r = await _save_blind(hass, r)
    await hass.async_block_till_done()
    data = dict(entry.subentries[sub.subentry_id].data)
    # The own version holds every field, so the controller's later changes
    # to that row don't apply
    own = data["rules_changed"]["default"]
    assert own["name"] == "Closed here" and own["target"] == "closed"
    assert own["wait"] is None and own["blind_conditions"] == []
    assert data["rules_added"] == [
        {
            "id": "x1",
            "name": "X2",
            "blind_conditions": [],
            "conditions": [],
            "target": "open",
            "after": "",  # stored as before: "" is the top
        }
    ]

    # Use the controller's row again; delete the extra row
    r = await to_menu()
    assert {"rule_reset", "rule_delete"} <= set(r["menu_options"])
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_reset"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rule": "default"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_delete"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rule": "x1"})
    )
    assert {"rule_reset", "rule_delete"}.isdisjoint(r["menu_options"])
    r = await _save_blind(hass, r)
    await hass.async_block_till_done()
    data = dict(entry.subentries[sub.subentry_id].data)
    assert "rules_changed" not in data and "rules_added" not in data


async def test_blind_stale_rule_differences(hass: HomeAssistant, covers, setup) -> None:
    """Differences for rows the controller's list no longer has are listed
    in the blind form and dropped when it's saved."""
    add_cover(hass, "cover.b")
    entry = await setup(
        {"rules": [{"id": "sun", "name": "Sun", "target": "shade"}]},
        [
            blind(
                "cover.b",
                rules_removed=["sun", "gone"],
                rules_changed={"sun": {"name": "Sonne"}, "old": {"name": "x"}},
                rules_added=[
                    {"id": "e1", "name": "Mine", "target": "closed", "after": "lost"},
                    {"id": "e2", "name": "Next", "target": "open", "after": "e1"},
                ],
            )
        ],
    )
    sub = next(iter(entry.subentries.values()))
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {"cover": "cover.b", "kind": "blind", "ignore_season": False}),
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"shade_choice": "default", "manual_override": "default"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"override": {}})
    )
    stale = r["description_placeholders"]["stale"].splitlines()
    assert stale[1:] == [
        "- Leave out row gone",
        "- Changes to row old",
        "- Extra row Mine: placed after row lost, now in the default place",
    ]
    # The leave-out select is filled in with existing rows only
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_leave_out"}
    )
    removed = next(k for k in r["data_schema"].schema if k == "rules_removed")
    assert removed.description == {"suggested_value": ["sun"]}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rules_removed": ["sun"]})
    )
    r = await _save_blind(hass, r)
    assert r["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    data = dict(entry.subentries[sub.subentry_id].data)
    assert data["rules_removed"] == ["sun"]
    assert data["rules_changed"] == {"sun": {"name": "Sonne"}}
    assert "after" not in data["rules_added"][0]
    assert data["rules_added"][1]["after"] == "e1"  # an extra row is an anchor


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
    fields = form_fields(r)
    assert fields["open_delay"].description == {"suggested_value": 5}
    assert fields["shade_delay"].description is None
    assert r["description_placeholders"]["open_delay_default"] == "20"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {"cover": "cover.b", "kind": "blind", "ignore_season": False}),
    )
    assert r["step_id"] == "shade"
    defaults = {str(k): k.default() for k in r["data_schema"].schema}
    assert defaults == {"shade_choice": "position", "manual_override": "off"}
    assert r["description_placeholders"]["shade_choice_default"] == "Position"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"shade_choice": "default", "manual_override": "default"})
    )
    # The controller's position action needs a position: own value shown
    assert r["step_id"] == "values"
    fields = form_fields(r)
    assert fields["shade_position"].description == {"suggested_value": 10}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"override": {}})
    )
    r = await _save_blind(hass, r)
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
        nest(
            r,
            {
                "cover": "cover.b",
                "kind": "blind",
                "shade_delay": 0,
                "open_delay": 15,
                "ignore_season": False,
            },
        ),
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {"shade_choice": "tilt_block_sun", "manual_override": "target_change"}),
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
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, values)
    )
    assert r["errors"] == {"base": "invalid_blind"}
    values["block_sun"]["tilt_calibration"] = "0:100, 40:50, 80:0"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, values)
    )
    r = await _save_blind(hass, r)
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
        fid, nest(r, {"shade_choice": "tilt", "awning_action": "position"})
    )
    assert r["step_id"] == "shade_action_values"
    assert _fields(r) == {
        "shade_position",
        "shade_tilt",
        "awning_position",
        "block_sun",
        "open_limit",
    }
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"shade_position": 10, "shade_tilt": 40, "awning_position": 70})
    )
    assert r["step_id"] == "init"
    # Favourite and fully out: only block the sun and the open limit
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "shade_action"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"shade_choice": "favourite", "awning_action": "open"})
    )
    assert _fields(r) == {"block_sun", "open_limit"}
    r = await hass.config_entries.options.async_configure(fid, nest(r, {}))
    assert r["step_id"] == "init"
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "override"}
    )
    assert _fields(r) == {"manual_override"}
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"manual_override": "time"})
    )
    assert _fields(r) == {
        "override_time",
        "override_min_move",
        "override_min_tilt",
        "travel_time",
    }
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
            {
                "override_time": "06:30:00",
                "override_min_move": 10,
                "override_min_tilt": 40,
                "travel_time": 90,
            },
        ),
    )
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    opts = entry.options
    assert opts["shade_action"] == "favourite" and opts["shade_tilt"] == 40
    assert opts["awning_action"] == "open" and opts["awning_position"] == 70
    assert opts["override_end"] == "time" and opts["override_time"] == "06:30:00"
    assert opts["override_enabled"] is True and opts["travel_time"] == 90
    assert opts["override_min_move"] == 10 and opts["override_min_tilt"] == 40


async def test_shading_defaults_on_the_controller(
    hass: HomeAssistant, covers, setup
) -> None:
    """Block the sun and the open limit: everything but the sensors is a
    controller default; a blind's empty field follows it, its own value
    replaces it."""
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b", slat_width=60.0)])
    sub = next(iter(entry.subentries.values()))
    fid = (await options(hass, entry))["flow_id"]
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "shade_action"}
    )
    r = await hass.config_entries.options.async_configure(
        fid, nest(r, {"shade_choice": "tilt_block_sun", "awning_action": "open"})
    )
    assert "profile_sensor" not in form_fields(r)
    values = {
        "block_sun": {
            "slat_width": 90,
            "slat_spacing": 75,
            "tilt_calibration": "nonsense",
            "tilt_margin": 4,
            "min_angle": 10,
            "retilt_change": 5,
            "retilt_interval": 10,
        },
        "open_limit": {
            "position_glass_top": 90,
            "position_glass_bottom": 5,
            "lift_change": 3,
            "lift_interval": 10,
        },
        "shade_position": 0,
    }
    r = await hass.config_entries.options.async_configure(fid, nest(r, values))
    assert r["errors"] == {"base": "invalid_calibration"}
    values["block_sun"]["tilt_calibration"] = "0:100, 80:0"
    r = await hass.config_entries.options.async_configure(fid, nest(r, values))
    assert r["step_id"] == "init"
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    opts = entry.options
    assert opts["tilt_calibration"] == [[0, 100], [80, 0]]
    assert opts["min_angle"] == 10 and opts["position_glass_top"] == 90
    settings = next(iter(entry.runtime_data.blinds.values())).settings
    assert settings["slat_width"] == 60  # the blind's own (stored before)
    assert settings["slat_spacing"] == 75 and settings["lift_change"] == 3

    # The blind: empty fields follow the controller, a value is its own
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "cover": "cover.b",
                "kind": "blind",
                "shade_delay": 0,
                "open_delay": 15,
                "ignore_season": False,
            },
        ),
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"shade_choice": "default", "manual_override": "off"})
    )
    assert _fields(r) == {"shade_position", "block_sun"}
    assert r["description_placeholders"]["tilt_calibration_default"] == "0:100, 80:0"
    assert form_fields(r)["slat_width"].description == {"suggested_value": 60.0}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "block_sun": {
                    "profile_sensor": "sensor.profile",
                    "tilt_margin": 8,
                }
            },
        ),
    )
    r = await _save_blind(hass, r)
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["profile_sensor"] == "sensor.profile"
    assert data["tilt_margin"] == 8
    for key in ("slat_width", "slat_spacing", "tilt_calibration", "min_angle"):
        assert key not in data, key
    settings = next(iter(entry.runtime_data.blinds.values())).settings
    assert settings["slat_width"] == 90 and settings["tilt_margin"] == 8
    assert settings["tilt_calibration"] == [[0, 100], [80, 0]]


async def test_validate_rules_messages(hass: HomeAssistant) -> None:
    import pytest
    import voluptuous as vol

    with pytest.raises(vol.Invalid, match="target"):
        await validate_rules(hass, [{"name": "x", "target": "explode"}])
    rules = await validate_rules(hass, {"name": "one", "target": "open"})
    assert rules[0]["id"] and rules[0]["name"] == "one"


async def test_back_everywhere(hass: HomeAssistant, covers, setup) -> None:
    """Every rule dialog can go back without changing anything; the blind's
    rule menu goes back to earlier steps, keeping what was entered."""
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"next_step_id": "rules"})
    for step, back in (
        ("rule_recipe", {"recipe": "back"}),
        ("rule_pick_edit", {"rule": "back"}),
        ("rule_move", {"rule": "back", "to": "__top__"}),
        ("rule_delete", {"rule": "back"}),
        ("rule_yaml", {"go_back": True, "rules_yaml": []}),
        ("rule_yaml", {"go_back": True}),
        (
            "rule_add",
            {
                "go_back": True,
                "name": "",
                "target": "hold",
                "shade_action_section": {},
            },
        ),
        # What the frontend sends with empty fields: it leaves them out
        ("rule_add", {"go_back": True}),
    ):
        r = await hass.config_entries.options.async_configure(
            fid, {"next_step_id": step}
        )
        r = await hass.config_entries.options.async_configure(fid, nest(r, back))
        assert r["step_id"] == "rules", step
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "init"})
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    # Nothing changed: still the default list
    assert [r["id"] for r in entry.options["rules"]] == [
        "wind",
        "rain",
        "master_off",
        "override",
        "mode_manual",
        "mode_set",
        "dry_after_rain",
        "heat",
        "awnings_away",
        "sun",
        "default",
    ]

    # The blind
    sub = next(iter(entry.subentries.values()))
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    basics = {"cover": "cover.b", "kind": "blind", "ignore_season": False}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, basics)
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"shade_choice": "default", "manual_override": "default"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"override": {}})
    )
    assert {"shade", "basics"} <= set(r["menu_options"])
    for step, back in (
        ("rule_pick_edit", {"rule": "back"}),
        (
            "rule_add",
            {
                "go_back": True,
                "name": "",
                "target": "hold",
                "shade_action_section": {},
            },
        ),
        ("rule_leave_out", {"go_back": True, "rules_removed": ["wind"]}),
        ("rule_yaml", {"go_back": True}),
    ):
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"], {"next_step_id": step}
        )
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"], nest(r, back)
        )
        assert r["step_id"] == "rules", step
    assert "Left out" not in r["description_placeholders"]["rules"]
    # Leave out a row, then go back to the basics and forward again: kept
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "rule_leave_out"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"rules_removed": ["master_off"]})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "basics"}
    )
    assert r["step_id"] == "basics"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {**basics, "open_delay": 7})
    )
    assert r["step_id"] == "shade"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"shade_choice": "close", "manual_override": "default"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"override": {}})
    )
    assert "Left out: Master switch off" in r["description_placeholders"]["rules"]
    # Back to the shade action: it shows what was chosen
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "shade"}
    )
    defaults = {str(k): k.default() for k in r["data_schema"].schema}
    assert defaults["shade_choice"] == "close"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"shade_choice": "close", "manual_override": "default"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"override": {}})
    )
    r = await _save_blind(hass, r)
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["rules_removed"] == ["master_off"]
    assert data["open_delay"] == 7 and data["shade_action"] == "close"


async def test_reset_rules_to_defaults(hass: HomeAssistant, covers, setup) -> None:
    """The rule list goes back to the release's defaults, only once confirmed."""
    entry = await setup({}, [])
    fid = (await options(hass, entry))["flow_id"]
    configure = hass.config_entries.options.async_configure
    await configure(fid, {"next_step_id": "rules"})
    await configure(fid, {"next_step_id": "rule_delete"})
    await configure(fid, {"rule": "wind"})
    await configure(fid, {"next_step_id": "rule_yaml"})
    r = await configure(fid, {"go_back": True})
    # Not confirmed (the default choice): nothing changes
    r = await configure(fid, {"next_step_id": "rule_defaults"})
    assert r["step_id"] == "rule_defaults"
    assert "Wind" in r["description_placeholders"]["defaults"]
    r = await configure(fid, {"reset": "back"})
    assert r["step_id"] == "rules"
    r = await configure(fid, {"next_step_id": "rule_defaults"})
    r = await configure(fid, {})
    assert r["step_id"] == "rules"
    r = await configure(fid, {"next_step_id": "init"})
    r = await configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    assert "wind" not in [r["id"] for r in entry.options["rules"]]

    # Confirmed: the default list, own rows gone
    fid = (await options(hass, entry))["flow_id"]
    await configure(fid, {"next_step_id": "rules"})
    await configure(fid, {"next_step_id": "rule_defaults"})
    r = await configure(fid, {"reset": "reset"})
    assert r["step_id"] == "rules"
    await configure(fid, {"next_step_id": "init"})
    await configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    assert entry.options["rules"] == default_rules()


async def test_rule_form_keeps_until_raised(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    fid = (await options(hass, entry))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"next_step_id": "rules"})
    r = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "rule_pick_edit"}
    )
    r = await hass.config_entries.options.async_configure(fid, nest(r, {"rule": "sun"}))
    assert "keep_until_raised" in form_fields(r)
    r = await hass.config_entries.options.async_configure(
        fid,
        nest(
            r,
            {
                "name": "Down",
                "blind_conditions": ["cover_not_open"],
                "target": "hold",
                "keep_until_raised": True,
                "shade_action_section": {"own_shade_action": False},
            },
        ),
    )
    assert r["step_id"] == "rules"
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "init"})
    r = await hass.config_entries.options.async_configure(fid, {"next_step_id": "save"})
    await hass.async_block_till_done()
    row = next(r for r in entry.options["rules"] if r["id"] == "sun")
    assert row["keep_until_raised"] is True
    assert row["blind_conditions"] == ["cover_not_open"]
