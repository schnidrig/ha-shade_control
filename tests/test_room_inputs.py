"""Window open (per blind), occupied (house, or per blind) and rain
protection (house)."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.shade_control.config_flow import suggest
from custom_components.shade_control.rules import (
    HEAT_ACTION,
    default_rules,
    insert_index,
    recipe_row,
)
from custom_components.shade_control.testing import TestInputs, from_form
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .conftest import FEATURES, add_cover, blind, blind_of, form_fields, nest, wait_idle

SUN = "binary_sensor.sun"
DOOR = "binary_sensor.door"
WINDOW = "binary_sensor.window"
HOUSE = "binary_sensor.someone_home"
ROOM = "binary_sensor.room"
RAIN = "binary_sensor.rain"
HOT = "input_boolean.hot"


def with_rows(*rows):
    rules = default_rules()
    for row in rows:
        rules.insert(insert_index(rules, row.pop("after", None)), row)
    return rules


def rule(blind_conditions, target="hold", **fields):
    return {
        "id": "x",
        "name": "X",
        "blind_conditions": blind_conditions,
        "target": target,
        **fields,
    }


# --- window --------------------------------------------------------------


async def test_door_lockout(hass: HomeAssistant, covers, setup) -> None:
    """Window open holds the blind, for every blind with one controller row;
    any of the blind's window sensors on is open."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.c")
    for entity_id in (SUN, DOOR, WINDOW):
        hass.states.async_set(entity_id, "off")
    rows = with_rows(recipe_row("door_lockout"))
    assert rows[2]["name"] == "Door lockout"  # just below rain protection
    entry = await setup(
        {"rules": rows, "shade_action": "close"},
        [
            blind("cover.b", sun_sensor=SUN, window_sensors=[DOOR, WINDOW]),
            blind("cover.c", sun_sensor=SUN),  # no window sensors: closed
        ],
    )
    covers.clear()
    hass.states.async_set(WINDOW, "on")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "hold"
    assert hass.states.get("sensor.c_target").state == "open"
    hass.states.async_set(SUN, "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.c")]
    # Closed again: the blind shades
    covers.clear()
    hass.states.async_set(WINDOW, "off")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_override_ended_by_the_door_lockout(
    hass: HomeAssistant, covers, setup
) -> None:
    """Raised by hand, then the door opens: the lockout ends the override
    and sends nothing. When the door closes, the shade is sent again, though
    it was the last command before the hand move."""
    add_cover(hass, "cover.b")
    for entity_id in (SUN, DOOR):
        hass.states.async_set(entity_id, "off")
    entry = await setup(
        {"rules": with_rows(recipe_row("door_lockout")), "shade_action": "close"},
        [blind("cover.b", sun_sensor=SUN, window_sensors=[DOOR])],
    )
    hass.states.async_set(SUN, "on")
    await wait_idle(hass, entry)
    hass.states.async_set(
        "cover.b", "closed", {"supported_features": FEATURES, "current_position": 0}
    )
    await wait_idle(hass, entry)
    covers.clear()
    # Up by hand to go out: an override
    hass.states.async_set(
        "cover.b",
        "open",
        {"supported_features": FEATURES, "current_position": 100},
        context=Context(user_id="abc"),
    )
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"
    hass.states.async_set(DOOR, "on")
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert (
        hass.states.get("sensor.b_target").attributes["rule"].endswith("Door lockout")
    )
    assert covers.simple() == []
    hass.states.async_set(DOOR, "off")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "shade"
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_window_unknown_holds(hass: HomeAssistant, covers, setup) -> None:
    """While no sensor is on and one is unknown, both forms are unknown: the
    row keeps its state and the rows below don't apply."""
    add_cover(hass, "cover.b")
    hass.states.async_set(DOOR, "off")
    hass.states.async_set(WINDOW, "off")
    entry = await setup(
        {"rules": [rule(["window_closed"], "closed"), rule([], "open", id="y")]},
        [blind("cover.b", window_sensors=[DOOR, WINDOW])],
    )
    b = blind_of(entry, "cover.b")
    assert b.target == "closed"
    covers.clear()
    hass.states.async_set(WINDOW, "unavailable")
    await wait_idle(hass, entry)
    assert b.target == "closed"  # still active: keeps applying
    assert b.conds[0] is None
    hass.states.async_set(DOOR, "on")  # one on: open, whatever the other says
    await wait_idle(hass, entry)
    assert b.target == "open"
    hass.states.async_set(DOOR, "off")
    await wait_idle(hass, entry)
    assert b.target == "hold"  # unknown, not active: holds
    assert "unknown: hold" in b.trace()[0]
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_night_cooling(hass: HomeAssistant, covers, setup) -> None:
    """Opens in front of an open window on hot nights, not by day."""
    add_cover(hass, "cover.b", state="closed", current_position=0)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    hass.states.async_set(SUN, "off")
    hass.states.async_set(HOT, "on")
    hass.states.async_set(WINDOW, "off")
    entry = await setup(
        {
            "hot_sensor": HOT,
            "rules": [recipe_row("night_cooling"), rule([], "closed", id="y")],
        },
        [blind("cover.b", sun_sensor=SUN, window_sensors=[WINDOW])],
    )
    covers.clear()
    hass.states.async_set(WINDOW, "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]
    covers.clear()
    hass.states.async_set(SUN, "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
    # By day the row doesn't apply, even with the window open and no sun
    hass.states.async_set(SUN, "off")
    await wait_idle(hass, entry)
    assert covers.simple()[-1] == ("open_cover", "cover.b")
    covers.clear()
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 10})
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.b").decision.rule["id"] == "y"
    assert covers.simple() == [("close_cover", "cover.b")]


# --- occupancy -----------------------------------------------------------


async def test_heat_nobody_home(hass: HomeAssistant, covers, setup) -> None:
    """Heat with nobody there closes fully; occupied blinds shade as usual.
    A blind's own occupancy sensors (its room's) replace the controller's
    (the house's). Unknown counts as occupied."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.c")
    hass.states.async_set(SUN, "on")
    hass.states.async_set(HOT, "on")
    hass.states.async_set(ROOM, "on")
    hass.states.async_set(HOUSE, "on")
    rows = [r for r in default_rules() if r["id"] != "heat"]
    heat_empty = {
        "id": "heat_empty",
        "name": "Heat, nobody home",
        "blind_conditions": ["sun", "hot", "not_occupied"],
        "conditions": [],
        "target": "shade",
        "shade_action": HEAT_ACTION,
        "blind_delays": True,
    }
    rows.insert(insert_index(rows, None), heat_empty)
    entry = await setup(
        {
            "hot_sensor": HOT,
            "rules": rows,
            "shade_action": "position",
            "occupancy_sensors": [HOUSE],
        },
        [
            blind("cover.b", sun_sensor=SUN, occupancy_sensors=[ROOM]),
            blind("cover.c", sun_sensor=SUN),
        ],
    )
    b, c = blind_of(entry, "cover.b"), blind_of(entry, "cover.c")
    assert b.occupancy_sensors == [ROOM] and c.occupancy_sensors == [HOUSE]
    assert b.decision.rule["id"] == "sun" and c.decision.rule["id"] == "sun"
    # The room empties: only the blind with the room's sensor reacts
    covers.clear()
    hass.states.async_set(ROOM, "off")
    await wait_idle(hass, entry)
    assert b.decision.rule["name"] == "Heat, nobody home"
    assert c.decision.rule["id"] == "sun"
    assert covers.simple() == [
        ("close_cover", "cover.b"),
        ("set_cover_tilt_position", "cover.b"),
    ]
    # Everybody leaves: the other blind follows the house's sensor
    hass.states.async_set(HOUSE, "off")
    await wait_idle(hass, entry)
    assert c.decision.rule["name"] == "Heat, nobody home"
    # Unknown: occupied (the row keeps for the open delay, as the sun row)
    hass.states.async_set(ROOM, "unavailable")
    await wait_idle(hass, entry)
    index = next(i for i, r in enumerate(b.rules) if r["name"] == "Heat, nobody home")
    assert b.conds[index] is False
    assert "leaving" in b.trace()[index]


# --- rain ----------------------------------------------------------------


async def test_rain_protection(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Rain retracts awnings and blinds set to protect from rain, also with
    the master switch off; slatted blinds stay. When it clears, after the
    hold time, the protected ones are re-sent."""
    add_cover(hass, "cover.awning", device_class="awning")
    add_cover(hass, "cover.screen")
    add_cover(hass, "cover.slats")
    hass.states.async_set(SUN, "on")
    hass.states.async_set(RAIN, "off")
    entry = await setup(
        {"rain_sensors": [RAIN], "shade_action": "position"},
        [
            blind("cover.awning", kind="awning", sun_sensor=SUN),
            blind("cover.screen", sun_sensor=SUN, rain_protect=True),
            blind("cover.slats", sun_sensor=SUN),
        ],
    )
    assert hass.states.get("binary_sensor.shade_control_rain_protection").state == (
        "off"
    )
    entry.runtime_data.set_master(False)
    covers.clear()
    hass.states.async_set(RAIN, "on")
    await wait_idle(hass, entry)
    assert sorted(covers.simple()) == [
        ("close_cover", "cover.awning"),
        ("open_cover", "cover.screen"),
    ]
    status = hass.states.get("binary_sensor.shade_control_rain_protection")
    assert status.state == "on" and status.attributes["state"] == "raining"
    # Master off: the slats would shade, simulated
    assert hass.states.get("sensor.slats_target").state == "shade_simulation"
    entry.runtime_data.set_master(True)
    await wait_idle(hass, entry)
    # Rain stops: the hold time (30 min by default) keeps protection on
    covers.clear()
    hass.states.async_set(RAIN, "off")
    await wait_idle(hass, entry)
    status = hass.states.get("binary_sensor.shade_control_rain_protection")
    assert status.state == "on" and status.attributes["state"] == "hold"
    freezer.tick(timedelta(minutes=29))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == []
    freezer.tick(timedelta(minutes=2))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert sorted(covers.simple()) == [
        ("open_cover", "cover.awning"),
        ("set_cover_position", "cover.screen"),
    ]
    assert hass.states.get("binary_sensor.shade_control_rain_protection").state == (
        "off"
    )


async def test_wind_status_keeps_its_attribute(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.wind", "on")
    await setup({"wind_sensors": ["binary_sensor.wind"]}, [blind("cover.b")])
    status = hass.states.get("binary_sensor.shade_control_wind_protection")
    assert status.state == "on" and status.attributes["state"] == "windy"
    # The sensors behind it, for the dashboard
    assert status.attributes["sensors"] == ["binary_sensor.wind"]
    rain = hass.states.get("binary_sensor.shade_control_rain_protection")
    assert rain.attributes["sensors"] == []


# --- test mode -----------------------------------------------------------


def test_from_form_new_inputs() -> None:
    test = from_form({"inputs": {"window": "unknown", "rain": "on", "occupied": "off"}})
    assert test.values == {"window": None, "rain": True, "occupied": False}
    assert from_form({"inputs": {"window": "on"}}).values == {"window": True}


async def test_simulate_new_inputs(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "on")
    rows = with_rows(recipe_row("door_lockout"))
    entry = await setup({"rules": rows}, [blind("cover.b", sun_sensor=SUN)])
    b = blind_of(entry, "cover.b")
    assert b.target == "shade"
    assert b.simulate(TestInputs({"window": True})).target == "hold"
    result = b.simulate(TestInputs({"window": None}))
    assert result.target == "hold" and "unknown: hold" in result.trace[2]
    # Rain protection doesn't apply to a blind without it
    assert b.simulate(TestInputs({"rain": True})).target == "shade"
    b.settings["rain_protect"] = True
    assert b.simulate(TestInputs({"rain": True})).target == "protected"
    assert b.live_inputs()["window"] is False  # no window sensors: closed
    assert b.live_inputs()["occupied"] is True  # no occupancy sensors


# --- suggestions and forms -----------------------------------------------


def _sensor(hass, unique_id: str, device_class: str, **kwargs) -> str:
    return (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "test",
            unique_id,
            original_device_class=device_class,
            original_name=unique_id,
            **kwargs,
        )
        .entity_id
    )


async def test_suggest_window_and_occupancy(hass: HomeAssistant) -> None:
    """By device class: window, door and opening sensors in the cover's area
    or on its device; occupancy and presence in its area; never motion.
    None of them is taken for a sun sensor."""
    config = MockConfigEntry(domain="test")
    config.add_to_hass(hass)
    area = ar.async_get(hass).async_create("Office")
    other = ar.async_get(hass).async_create("Kitchen")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config.entry_id, identifiers={("test", "cover")}
    )
    reg = er.async_get(hass)
    cover = reg.async_get_or_create(
        "cover", "test", "c", device_id=device.id, original_name="Blind"
    )
    reg.async_update_entity(cover.entity_id, area_id=area.id)
    add_cover(hass, cover.entity_id)
    window = _sensor(hass, "w", "window")
    door = _sensor(hass, "d", "door")
    on_device = _sensor(hass, "o", "opening", device_id=device.id)
    presence = _sensor(hass, "p", "presence")
    motion = _sensor(hass, "m", "motion")
    elsewhere = _sensor(hass, "e", "window")
    for entity_id in (window, door, presence, motion):
        reg.async_update_entity(entity_id, area_id=area.id)
    reg.async_update_entity(elsewhere, area_id=other.id)
    s = suggest(hass, cover.entity_id)
    assert s["window_sensors"] == sorted([window, door, on_device])
    assert s["occupancy_sensors"] == [presence]
    assert "sun_sensor" not in s  # the only other one is a motion sensor


async def test_flow_new_fields(hass: HomeAssistant, covers) -> None:
    """The found-sensors table shows window and occupancy sensors, bulk add
    stores them, and rain sensors are asked for at setup."""
    area = ar.async_get(hass).async_create("Office")
    reg = er.async_get(hass)
    cover = reg.async_get_or_create("cover", "test", "c")
    reg.async_update_entity(cover.entity_id, area_id=area.id)
    add_cover(hass, cover.entity_id)
    window = _sensor(hass, "w", "window")
    reg.async_update_entity(window, area_id=area.id)
    r = await hass.config_entries.flow.async_init(
        "shade_control", context={"source": SOURCE_USER}
    )
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"],
        nest(
            r,
            {
                "covers": [cover.entity_id],
                "rain_sensors": [RAIN],
                "occupancy_sensors": [HOUSE],
            },
        ),
    )
    assert f"| {window} | – |" in r["description_placeholders"]["matches"]
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], nest(r, {"use_suggestions": True})
    )
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries("shade_control")[0]
    assert entry.options["rain_sensors"] == [RAIN]
    assert entry.options["occupancy_sensors"] == [HOUSE]
    (sub,) = entry.subentries.values()
    assert sub.data["window_sensors"] == [window]
    # The blind's form: rain protection off for a blind, on for an awning
    r = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "blind"),
        context={"source": "reconfigure", "subentry_id": sub.subentry_id},
    )
    fields = form_fields(r)
    assert {"window_sensors", "occupancy_sensors", "rain_protect"} <= set(fields)
    assert fields["rain_protect"].default() is False


# --- inputs attribute ----------------------------------------------------


async def test_inputs_attribute(hass: HomeAssistant, covers, setup) -> None:
    """The target sensor names the blind's input entities by setting, only
    those set; the house's occupancy sensors for a blind without its own."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.c")
    for entity_id in (SUN, WINDOW, HOUSE, ROOM):
        hass.states.async_set(entity_id, "on")
    await setup(
        {"occupancy_sensors": [HOUSE]},
        [
            blind(
                "cover.b",
                sun_sensor=SUN,
                window_sensors=[WINDOW],
                occupancy_sensors=[ROOM],
            ),
            blind("cover.c", sun_sensor=SUN),
        ],
    )
    assert hass.states.get("sensor.b_target").attributes["inputs"] == {
        "sun_sensor": SUN,
        "window_sensors": [WINDOW],
        "occupancy_sensors": [ROOM],
    }
    assert hass.states.get("sensor.c_target").attributes["inputs"] == {
        "sun_sensor": SUN,
        "occupancy_sensors": [HOUSE],
    }


async def test_rule_inputs_attribute(hass: HomeAssistant, covers, setup) -> None:
    """The master switch lists every entity the rows look at, with the rows:
    from HA conditions and from blind conditions (rain only where rain
    protection applies), each row name once."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.a", device_class="awning")
    holidays = "input_boolean.holidays"
    for entity_id in (SUN, HOUSE, RAIN, HOT, holidays):
        hass.states.async_set(entity_id, "off")
    night = {
        "id": "night_away",
        "name": "Night, nobody home",
        "blind_conditions": ["not_occupied"],
        "conditions": [{"condition": "state", "entity_id": holidays, "state": "on"}],
        "target": "closed",
    }
    await setup(
        {
            "hot_sensor": HOT,
            "rain_sensors": [RAIN],
            "occupancy_sensors": [HOUSE],
            "rules": with_rows(night),
        },
        [
            blind("cover.b", sun_sensor=SUN),
            blind("cover.a", kind="awning", sun_sensor=SUN),
        ],
    )
    attributes = hass.states.get("switch.shade_control_automation").attributes
    assert attributes["rule_inputs"] == {
        HOUSE: ["Night, nobody home", "Nobody home: awnings in"],
        HOT: ["Heat: close fully"],
        holidays: ["Night, nobody home"],
        RAIN: ["Rain protection"],
        SUN: ["Heat: close fully", "Sun: shade"],
    }
