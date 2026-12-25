"""Awnings (docs/awnings.md): following the extension, limits, the
valance, the awning's modes, and the blinds behind an awning (Ignore the
awning)."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant

from .conftest import add_cover, blind, blind_of, wait_idle

SUN = "binary_sensor.sun"
EXTENSION = "sensor.extension"
WITH_AWNING = "sensor.limit_with_awning"
LIMIT = "sensor.limit"


def awning(**data):
    """An awning that follows the extension sensor while the sun shines."""
    return blind(
        "cover.awning",
        kind="awning",
        sun_sensor=SUN,
        awning_action="follow_extension",
        extension_sensor=EXTENSION,
        **data,
    )


def window(**data):
    """A blind behind the awning, its lift following the open limit."""
    return blind(
        "cover.b",
        sun_sensor=SUN,
        shade_action="position",
        lift_mode="open_limit",
        open_limit_sensor=LIMIT,
        open_limit_awning_sensor=WITH_AWNING,
        shaded_by=["cover.awning"],
        **data,
    )


def positions(covers, entity_id: str) -> list[int]:
    return [
        c.data["position"]
        for c in covers.calls
        if c.entity_id == entity_id and c.service == "set_cover_position"
    ]


def inputs(hass: HomeAssistant, extension="42", limit="30", with_awning="80"):
    add_cover(hass, "cover.awning", "closed", device_class="awning", current_position=0)
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "on")
    hass.states.async_set(EXTENSION, extension)
    hass.states.async_set(LIMIT, limit)
    hass.states.async_set(WITH_AWNING, with_awning)
    hass.states.async_set("binary_sensor.home", "on")


async def test_follow_the_extension(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Rounded up (further out); out at any change, in only by the minimum
    change; the furthest-out limit."""
    inputs(hass)
    entry = await setup(
        {"lift_change": 5, "lift_interval": 0},
        [awning(furthest_out=80)],
    )
    assert positions(covers, "cover.awning") == [45]
    covers.clear()
    hass.states.async_set(EXTENSION, "46")  # out: any change
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [50]
    covers.clear()
    hass.states.async_set(EXTENSION, "47")  # the same step
    await wait_idle(hass, entry)
    assert covers.calls == []
    hass.states.async_set(EXTENSION, "42")  # in by a step
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [45]
    covers.clear()
    hass.states.async_set(EXTENSION, "95")  # the limit
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [80]
    covers.clear()
    hass.states.async_set(SUN, "off")  # no sun: in
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.awning")]


async def test_extension_unknown_takes_the_fixed_position(
    hass: HomeAssistant, covers, setup
) -> None:
    inputs(hass, extension="unknown")
    await setup({"awning_position": 60}, [awning()])
    assert positions(covers, "cover.awning") == [60]


async def test_moved_out_too_far_is_sent_back(
    hass: HomeAssistant, covers, setup
) -> None:
    inputs(hass)
    hass.states.async_set(SUN, "off")
    entry = await setup({}, [awning(furthest_out=70)])
    covers.clear()
    hass.states.async_set(  # a remote press, still going
        "cover.awning",
        "opening",
        {"supported_features": 15, "current_position": 90, "device_class": "awning"},
        context=Context(user_id="someone"),
    )
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [70]


async def test_valance_follows_and_comes_up_first(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    inputs(hass)
    add_cover(hass, "cover.valance", "open", device_class="awning")
    hass.states.async_set("sensor.valance", "30")
    entry = await setup(
        {"lift_change": 5},
        [awning(valance_cover="cover.valance", valance_sensor="sensor.valance")],
    )
    # Out first, then the valance 30 % down (position 30, as an awning counts)
    assert covers.simple() == [
        ("set_cover_position", "cover.awning"),
        ("set_cover_position", "cover.valance"),
    ]
    assert positions(covers, "cover.valance") == [30]
    # The card finds the valance cover in the target's inputs
    inputs_ = hass.states.get("sensor.awning_target").attributes["inputs"]
    assert inputs_["valance_cover"] == "cover.valance"
    covers.clear()
    hass.states.async_set("sensor.valance", "50")
    await wait_idle(hass, entry)
    assert positions(covers, "cover.valance") == [50]
    covers.clear()
    hass.states.async_set(SUN, "off")
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    # Up (0) before the awning comes in
    assert covers.simple() == [
        ("set_cover_position", "cover.valance"),
        ("close_cover", "cover.awning"),
    ]
    assert positions(covers, "cover.valance") == [0]


async def test_the_valance_alone(hass: HomeAssistant, covers, setup) -> None:
    """Low sun from the side: the extension 0, the valance fully down. The
    awning stays in, the valance comes down, and the blind behind it counts
    the awning's shade, at once."""
    inputs(hass, extension="0")
    add_cover(hass, "cover.valance", "open", device_class="awning")
    hass.states.async_set("sensor.valance", "100")
    await setup(
        {"lift_change": 5},
        [
            awning(valance_cover="cover.valance", valance_sensor="sensor.valance"),
            window(),
        ],
    )
    assert hass.states.get("sensor.awning_target").state == "shade"
    assert positions(covers, "cover.valance") == [100]
    assert all(p == 0 for p in positions(covers, "cover.awning"))
    assert ("open_cover", "cover.awning") not in covers.simple()
    # At once: the awning, sent in while in, doesn't move
    assert positions(covers, "cover.b") == [80]


async def test_auto_nobody_home_awnings_in(hass: HomeAssistant, covers, setup) -> None:
    """Auto: the awning follows the extension and the blind behind it counts
    its shade; nobody home: the awning comes in and the blind follows the
    open limit without it, at once."""
    inputs(hass)
    entry = await setup(
        {"occupancy_sensors": ["binary_sensor.home"]}, [awning(), window()]
    )
    assert hass.states.get("select.awning_mode").state == "auto"
    assert positions(covers, "cover.awning") == [45]
    assert positions(covers, "cover.b") == [80]
    covers.clear()

    hass.states.async_set("binary_sensor.home", "off")
    await wait_idle(hass, entry)
    assert ("close_cover", "cover.awning") in covers.simple()
    assert positions(covers, "cover.b") == [30]
    target = hass.states.get("sensor.awning_target")
    assert target.attributes["rule"] == "9. Nobody home: awnings in"
    # A blind never matches the awnings' row
    assert hass.states.get("sensor.b_target").attributes["rule"] != (
        "9. Nobody home: awnings in"
    )


async def test_ignore_the_awning(hass: HomeAssistant, covers, setup) -> None:
    """A blind behind an awning: its switch Ignore the awning makes its lift
    follow the open limit without the awning, at once, and survives a
    restart; off again, it counts the awning."""
    inputs(hass)
    entry = await setup({}, [awning(), window()])
    switch = "switch.b_ignore_awning"
    assert hass.states.get(switch).state == "off"
    assert hass.states.get("switch.awning_ignore_awning") is None
    assert positions(covers, "cover.b") == [80]
    covers.clear()
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": switch}, blocking=True
    )
    await wait_idle(hass, entry)
    assert hass.states.get(switch).state == "on"
    assert positions(covers, "cover.b") == [30]
    assert "cover.awning" not in {c.entity_id for c in covers.calls}
    assert blind_of(entry, "cover.b").as_dict()["ignore_awning"] is True
    covers.clear()
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": switch}, blocking=True
    )
    await wait_idle(hass, entry)
    assert positions(covers, "cover.b") == [80]


async def test_awning_by_hand(hass: HomeAssistant, covers, setup) -> None:
    """By hand (manual): the awning isn't moved; the blind behind it counts
    its shade wherever it is."""
    inputs(hass)
    entry = await setup({}, [awning(), window(lift_interval=0)])
    options = hass.states.get("select.awning_mode").attributes["options"]
    assert options == ["manual", "open", "closed", "shade", "auto"]
    covers.clear()
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": "select.awning_mode", "option": "manual"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.calls == []
    assert hass.states.get("sensor.awning_target").state == "hold"
    hass.states.async_set(EXTENSION, "90")
    hass.states.async_set(WITH_AWNING, "70")  # moved by hand: less shade
    await wait_idle(hass, entry)
    assert "cover.awning" not in {c.entity_id for c in covers.calls}
    assert positions(covers, "cover.b") == [70]


async def test_row_ignores_the_awning(hass: HomeAssistant, covers, setup) -> None:
    """A row's own shade action can ignore the awning: the blinds it
    applies to follow the open limit without it."""
    from custom_components.shade_control.rules import default_rules

    inputs(hass)
    rules = default_rules()
    sun = next(r for r in rules if r["id"] == "sun")
    sun["shade_action"] = {
        "shade_action": "position",
        "lift_mode": "open_limit",
        "ignore_awning": True,
    }
    await setup({"rules": rules}, [awning(), window()])
    assert positions(covers, "cover.b") == [30]


async def test_blind_waits_for_its_awning(hass: HomeAssistant, covers, setup) -> None:
    """While its awning moves, a blind that follows the open limit with the
    awning holds; once the awning has stopped, it follows."""
    inputs(hass)
    entry = await setup({}, [awning(), window()])
    awning_blind = blind_of(entry, "cover.awning")
    b = blind_of(entry, "cover.b")
    covers.clear()
    hass.states.async_set(
        "cover.awning",
        "opening",
        {"supported_features": 15, "current_position": 20, "device_class": "awning"},
    )
    await wait_idle(hass, entry)
    hass.states.async_set(WITH_AWNING, "60")
    await wait_idle(hass, entry)
    assert b.awning_busy
    assert positions(covers, "cover.b") == []
    hass.states.async_set(
        "cover.awning",
        "open",
        {"supported_features": 15, "current_position": 45, "device_class": "awning"},
    )
    await wait_idle(hass, entry)
    assert not b.awning_busy
    assert positions(covers, "cover.b") == [60]
    assert not awning_blind.going_in


async def test_without_awnings_nothing_changes(
    hass: HomeAssistant, covers, setup
) -> None:
    """A blind without awning settings: no awning modes, the plain open
    limit."""
    inputs(hass)
    entry = await setup(
        {},
        [
            blind(
                "cover.b",
                sun_sensor=SUN,
                shade_action="position",
                lift_mode="open_limit",
                open_limit_sensor=LIMIT,
            )
        ],
    )
    assert hass.states.get("switch.b_ignore_awning") is None
    assert not blind_of(entry, "cover.b")._uses_awning_limit()
    assert positions(covers, "cover.b") == [30]


# --- forms -----------------------------------------------------------------


async def test_suggestions_from_sun_exposure(hass: HomeAssistant) -> None:
    """An awning: sun_exposure's extension sensor that names its cover, and
    the valance's. A window under an awning: its open limit with awning and
    the awnings' covers."""
    from custom_components.shade_control.config_flow import suggest
    from homeassistant.helpers import entity_registry as er

    reg = er.async_get(hass)
    add_cover(hass, "cover.terrace", device_class="awning")
    extension = reg.async_get_or_create(
        "sensor", "sun_exposure", "awning_abc_clear_sky_extension"
    ).entity_id
    valance = reg.async_get_or_create(
        "sensor", "sun_exposure", "awning_abc_clear_sky_valance"
    ).entity_id
    sunshine = reg.async_get_or_create(
        "binary_sensor", "sun_exposure", "awning_abc_sunshine"
    ).entity_id
    needed = reg.async_get_or_create(
        "binary_sensor", "sun_exposure", "awning_abc_clear_sky_awning_needed"
    ).entity_id
    hass.states.async_set(
        extension, "40", {"cover": "cover.terrace", "valance_cover": "cover.valance"}
    )
    s = suggest(hass, "cover.terrace")
    assert s["kind"] == "awning"
    assert s["extension_sensor"] == extension
    assert (s["valance_sensor"], s["valance_cover"]) == (valance, "cover.valance")
    # Its own Sunshine and Clear-sky awning needed, not a window's
    assert s["sun_sensor"] == sunshine
    assert s["open_delay_enable"] == needed

    ent = reg.async_get_or_create("cover", "demo", "living_room_2")
    reg.async_update_entity(ent.entity_id, original_name="Living Room")
    add_cover(hass, ent.entity_id, friendly_name="Living Room")
    with_awning = reg.async_get_or_create(
        "sensor", "sun_exposure", "sun_exposure_Living Room_open_limit_with_awning"
    ).entity_id
    reg.async_get_or_create(
        "sensor", "sun_exposure", "sun_exposure_Living Room_clear_sky_open_limit"
    )
    hass.states.async_set(with_awning, "80", {"awning_covers": ["cover.terrace"]})
    s = suggest(hass, ent.entity_id)
    assert s["open_limit_awning_sensor"] == with_awning
    assert s["shaded_by"] == ["cover.terrace"]


async def test_awning_form(hass: HomeAssistant, covers, setup) -> None:
    """The awning's own settings in its values step."""
    from homeassistant.config_entries import SOURCE_USER
    from homeassistant.data_entry_flow import FlowResultType

    from .conftest import nest

    inputs(hass)
    entry = await setup({}, [window()])
    r = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "blind"), context={"source": SOURCE_USER}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"cover": "cover.awning"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"cover": "cover.awning", "kind": "awning"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {"awning_action": "follow_extension", "manual_override": "default"},
    )
    assert r["step_id"] == "values"
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "awning_section": {"extension_sensor": EXTENSION, "furthest_out": 80.0},
            "override": {},
        },
    )
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "save"}
    )
    await wait_idle(hass, entry)
    data = next(
        s.data for s in entry.subentries.values() if s.data["cover"] == "cover.awning"
    )
    assert data["extension_sensor"] == EXTENSION
    assert data["furthest_out"] == 80
    assert "shaded_by" not in data


async def test_editing_fills_in_the_awning_suggestions(
    hass: HomeAssistant, covers, setup
) -> None:
    """A blind and an awning added before sun_exposure described the awning:
    editing them offers and saves sun_exposure's sensors; a blind that has
    them keeps its own."""
    from homeassistant.config_entries import SOURCE_RECONFIGURE
    from homeassistant.helpers import entity_registry as er

    from .conftest import nest

    reg = er.async_get(hass)
    inputs(hass)
    extension = reg.async_get_or_create(
        "sensor", "sun_exposure", "awning_abc_clear_sky_extension"
    ).entity_id
    hass.states.async_set(extension, "40", {"cover": "cover.awning"})
    with_awning = reg.async_get_or_create(
        "sensor", "sun_exposure", "sun_exposure_b_open_limit_with_awning"
    ).entity_id
    hass.states.async_set(with_awning, "80", {"awning_covers": ["cover.awning"]})
    add_cover(hass, "cover.b", friendly_name="B")
    plain = {
        "cover": "cover.b",
        "sun_sensor": SUN,
        "shade_action": "position",
        "lift_mode": "open_limit",
    }
    entry = await setup(
        {},
        [
            blind("cover.awning", kind="awning", sun_sensor=SUN),
            blind(**{**plain, "open_limit_sensor": LIMIT}),
        ],
    )

    async def edit(cover: str) -> dict:
        sub = next(s for s in entry.subentries.values() if s.data["cover"] == cover)
        r = await hass.config_entries.subentries.async_init(
            (entry.entry_id, "blind"),
            context={"source": SOURCE_RECONFIGURE, "subentry_id": sub.subentry_id},
        )
        keep = ("cover", "kind", "sun_sensor")
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"], nest(r, {k: v for k, v in sub.data.items() if k in keep})
        )
        r = await hass.config_entries.subentries.async_configure(r["flow_id"], {})
        assert r["step_id"] == "values"
        suggested = {
            str(field): field.description["suggested_value"]
            for name, value in r["data_schema"].schema.items()
            if hasattr(value, "schema")
            for field in value.schema.schema
            if (field.description or {}).get("suggested_value") is not None
        }
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"],
            {
                str(name): {
                    str(f): suggested[str(f)]
                    for f in value.schema.schema
                    if str(f) in suggested
                }
                for name, value in r["data_schema"].schema.items()
                if hasattr(value, "schema")
            },
        )
        r = await hass.config_entries.subentries.async_configure(
            r["flow_id"], {"next_step_id": "save"}
        )
        await wait_idle(hass, entry)
        return next(
            s.data for s in entry.subentries.values() if s.data["cover"] == cover
        )

    assert (await edit("cover.awning"))["extension_sensor"] == extension
    data = await edit("cover.b")
    assert data["open_limit_awning_sensor"] == with_awning
    assert data["shaded_by"] == ["cover.awning"]
    # Its own stay its own
    hass.config_entries.async_update_subentry(
        entry,
        next(s for s in entry.subentries.values() if s.data["cover"] == "cover.b"),
        data={**data, "open_limit_awning_sensor": WITH_AWNING},
    )
    data = await edit("cover.b")
    assert data["open_limit_awning_sensor"] == WITH_AWNING


async def test_row_shade_action_ignore_awning_form(hass: HomeAssistant) -> None:
    """A row's own shade action: "ignore the awning" is stored only when
    on, and named in the row's label."""
    from custom_components.shade_control.config_flow import (
        _own_action_text,
        _rule_from_input,
    )

    base = {"id": "x"}
    section = {"own_shade_action": True, "awning_action": "open"}
    rule = await _rule_from_input(
        hass,
        {"target": "shade", "shade_action_section": {**section}},
        base,
    )
    assert rule["shade_action"] == {"awning_action": "open"}
    section["ignore_awning"] = True
    rule = await _rule_from_input(
        hass, {"target": "shade", "shade_action_section": section}, base
    )
    assert rule["shade_action"]["ignore_awning"] is True
    assert "ignores the awning" in _own_action_text(rule["shade_action"], {})


# --- dry after rain --------------------------------------------------------

RAIN = "binary_sensor.rain"
WIND = "binary_sensor.wind"


async def _rain(hass, entry, on: bool) -> None:
    hass.states.async_set(RAIN, "on" if on else "off")
    await wait_idle(hass, entry)


async def test_dry_after_rain(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Taken in wet: once the rain has ended (and the hold time), fully out
    for the minutes set, then back to its target."""
    inputs(hass)
    hass.states.async_set(RAIN, "off")
    entry = await setup(
        {"rain_sensors": [RAIN], "rain_hold": 0}, [awning(dry_after_rain=30)]
    )
    awning_blind = blind_of(entry, "cover.awning")
    assert positions(covers, "cover.awning") == [45]
    covers.clear()
    await _rain(hass, entry, True)
    assert covers.simple() == [("close_cover", "cover.awning")]
    assert awning_blind.wet
    covers.clear()
    await _rain(hass, entry, False)
    assert covers.simple() == [("open_cover", "cover.awning")]  # fully out
    assert hass.states.get("sensor.awning_target").attributes["rule"] == (
        "7. Dry after rain"
    )
    covers.clear()
    freezer.tick(timedelta(minutes=31))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [45]  # the sun row again
    assert not awning_blind.wet


async def test_no_drying_when_it_was_in_or_windy(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    inputs(hass)
    hass.states.async_set(SUN, "off")
    hass.states.async_set(RAIN, "off")
    hass.states.async_set(WIND, "off")
    entry = await setup(
        {
            "rain_sensors": [RAIN],
            "rain_hold": 0,
            "wind_sensors": [WIND],
            "wind_hold": 0,
        },
        [awning(dry_after_rain=30)],
    )
    awning_blind = blind_of(entry, "cover.awning")
    # In when the rain came: dry
    await _rain(hass, entry, True)
    assert not awning_blind.wet
    await _rain(hass, entry, False)
    assert not awning_blind.drying()

    # Out when the rain came, windy when it ended: waits for calm
    add_cover(hass, "cover.awning", "open", device_class="awning", current_position=60)
    await _rain(hass, entry, True)
    assert awning_blind.wet
    hass.states.async_set(WIND, "on")
    await wait_idle(hass, entry)
    await _rain(hass, entry, False)
    assert not awning_blind.drying()
    covers.clear()
    hass.states.async_set(WIND, "off")
    await wait_idle(hass, entry)
    assert awning_blind.drying()
    assert ("open_cover", "cover.awning") in covers.simple()
