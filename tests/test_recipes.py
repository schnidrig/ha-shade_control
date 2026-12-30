"""User rows with Home Assistant conditions, recipes and re-evaluation."""

from datetime import datetime, timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.shade_control.rules import (
    default_rules,
    insert_index,
    recipe_row,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .conftest import add_cover, blind, blind_of, wait_idle


def with_rows(*rows):
    rules = default_rules()
    for row in rows:
        rules.insert(insert_index(rules, row.pop("after", None)), row)
    return rules


async def test_night_presence(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Zurich")
    freezer.move_to(
        datetime(2026, 12, 7, 17, 0, tzinfo=dt_util.get_default_time_zone())
    )
    add_cover(hass, "cover.b")
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 2})
    hass.states.async_set("binary_sensor.someone_home", "on")
    rules = with_rows(recipe_row("night_away"), recipe_row("night_home"))
    entry = await setup(
        {"rules": rules, "occupancy_sensors": ["binary_sensor.someone_home"]},
        [blind("cover.b")],
    )
    covers.clear()
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -7})
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "hold"
    assert (
        hass.states.get("sensor.b_target").attributes["rule"]
        == "9. Night, someone home"
    )
    hass.states.async_set("binary_sensor.someone_home", "off")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
    # A mode chosen by hand wins over the night rows
    covers.clear()
    blind_of(entry, "cover.b").set_mode("open")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]
    # Next morning, nobody home: closed until 07:30, though the sun is up
    blind_of(entry, "cover.b").set_mode("auto")
    freezer.move_to(datetime(2026, 12, 8, 7, 0, tzinfo=dt_util.get_default_time_zone()))
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 1})
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "closed"


async def test_workday_morning_with_input_datetime(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Zurich")
    freezer.move_to(datetime(2026, 12, 7, 6, 0, tzinfo=dt_util.get_default_time_zone()))
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.workday_sensor", "on")
    hass.states.async_set(
        "input_datetime.wake_up_workday",
        "06:30:00",
        {"has_date": False, "has_time": True, "hour": 6, "minute": 30, "second": 0},
    )
    rules = with_rows(recipe_row("morning_workday"))
    entry = await setup({"rules": rules}, [blind("cover.b")])
    assert hass.states.get("sensor.b_target").state == "closed"
    covers.clear()
    freezer.tick(timedelta(minutes=31))
    async_fire_time_changed(hass)  # the minute tick
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_time_with_weekdays_and_hot_morning(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Zurich")
    freezer.move_to(
        datetime(2026, 12, 5, 6, 0, tzinfo=dt_util.get_default_time_zone())
    )  # Saturday
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.c")
    hass.states.async_set("input_boolean.season", "on")
    hass.states.async_set("input_boolean.hot", "on")
    weekday_row = {
        "id": "wd",
        "name": "Weekday mornings",
        "conditions": [
            {
                "condition": "time",
                "after": "00:00",
                "before": "07:00",
                "weekday": ["mon", "tue", "wed", "thu", "fri"],
            }
        ],
        "target": "closed",
    }
    entry = await setup(
        {
            "rules": with_rows(weekday_row),
            "season_sensor": "input_boolean.season",
            "hot_sensor": "input_boolean.hot",
        },
        [blind("cover.b"), blind("cover.c", rules_added=[recipe_row("early_morning")])],
    )
    assert hass.states.get("sensor.b_target").state == "open"  # Saturday
    assert hass.states.get("sensor.c_target").state == "closed"  # dark early morning
    hass.states.async_set("input_boolean.hot", "off")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.c_target").state == "open"


async def test_calendar_row(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("calendar.blinds", "off", {"message": "Shade"})
    entry = await setup(
        {"rules": with_rows(recipe_row("calendar"))}, [blind("cover.b")]
    )
    assert hass.states.get("sensor.b_target").state == "open"
    covers.clear()
    hass.states.async_set("calendar.blinds", "on", {"message": "Shade"})
    await wait_idle(hass, entry)
    assert covers.simple() == [("stop_cover", "cover.b")]
    hass.states.async_set("calendar.blinds", "on", {"message": "something else"})
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "open"


async def test_row_timing_and_own_shade_action(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("media_player.tv", "off")
    hass.states.async_set("binary_sensor.shade", "on")
    row = {
        "id": "glare",
        "name": "Glare",
        "blind_conditions": ["sun"],
        "conditions": [
            {"condition": "state", "entity_id": "media_player.tv", "state": "on"}
        ],
        "target": "shade",
        "wait": 2,
        "shade_action": {"shade_action": "position", "shade_position": 20},
        "after": "mode_set",
    }
    entry = await setup(
        {"rules": with_rows(row), "shade_delay": 0},
        [blind("cover.b", sun_sensor="binary_sensor.shade")],
    )
    covers.clear()
    hass.states.async_set("media_player.tv", "on")
    await wait_idle(hass, entry)
    assert covers.simple() == []
    freezer.tick(timedelta(minutes=2, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("set_cover_position", "cover.b")]
    assert covers.calls[0].data == {"position": 20}


async def test_invalid_condition_never_matches(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    row = {
        "id": "bad",
        "name": "Bad",
        "conditions": [{"condition": "nonsense"}],
        "target": "closed",
    }
    await setup({"rules": with_rows(row)}, [blind("cover.b")])
    state = hass.states.get("sensor.b_target")
    assert state.state == "open"
    assert "Bad" in state.attributes["errors"][0]


async def test_unknown_blind_condition_warns(
    hass: HomeAssistant, covers, setup, caplog
) -> None:
    """A stored row with a blind condition the code doesn't know (e.g. from an
    older version) never applies, and says so."""
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.sun", "on")
    row = {
        "id": "old",
        "name": "Old",
        "blind_conditions": ["shade"],
        "target": "closed",
        "after": "mode_set",
    }
    await setup(
        {"rules": with_rows(row)},
        [blind("cover.b", sun_sensor="binary_sensor.sun")],
    )
    state = hass.states.get("sensor.b_target")
    assert state.attributes["rule"] != "Old"
    assert "unknown blind condition shade" in state.attributes["errors"][0]
    assert "Unknown blind condition shade in" in caplog.text


async def test_set_mode_by_area(hass: HomeAssistant, covers, setup) -> None:
    from homeassistant.helpers import area_registry as ar, device_registry as dr

    add_cover(hass, "cover.b")
    add_cover(hass, "cover.c")
    entry = await setup({}, [blind("cover.b"), blind("cover.c")])
    area = ar.async_get(hass).async_create("Upstairs")
    device = dr.async_get(hass).async_get_device_by_identifier(
        ("shade_control", blind_of(entry, "cover.b").id), entry.entry_id
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    covers.clear()
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"area_id": area.id, "mode": "closed"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_night_recipes(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """The night recipes together: an empty house closes (slats open in
    heat), someone home holds, and what's down at dawn stays until raised."""
    from homeassistant.core import Context

    from .conftest import FEATURES

    await hass.config.async_set_time_zone("Europe/Zurich")
    freezer.move_to(datetime(2026, 7, 1, 22, 0, tzinfo=dt_util.get_default_time_zone()))
    add_cover(hass, "cover.b")
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    hass.states.async_set("zone.home", "0")
    hass.states.async_set("binary_sensor.someone_home", "off")
    hass.states.async_set("sensor.outdoor", "25")
    rules = with_rows(
        *(
            recipe_row(r)
            for r in (
                "night_away_hot",
                "night_away",
                "keep_down_at_dawn",
                "night_home",
            )
        )
    )
    entry = await setup(
        {
            "rules": rules,
            "occupancy_sensors": ["binary_sensor.someone_home"],
            "hot_sensor": "sensor.outdoor",
        },
        [blind("cover.b")],
    )
    target = hass.states.get("sensor.b_target")
    assert target.attributes["rule"] == "7. Night, nobody home, hot season"
    assert covers.simple() == [
        ("close_cover", "cover.b"),
        ("set_cover_tilt_position", "cover.b"),
    ]
    assert covers.calls[1].data == {"tilt_position": 100}
    # Someone comes home: hold; lowered by hand, it stays at dawn
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.someone_home", "on")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "hold"
    covers.clear()
    hass.states.async_set(
        "cover.b",
        "open",
        {"supported_features": FEATURES, "current_position": 30},
        context=Context(user_id="abc"),
    )
    await wait_idle(hass, entry)
    freezer.move_to(datetime(2026, 7, 2, 8, 0, tzinfo=dt_util.get_default_time_zone()))
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 10})
    await wait_idle(hass, entry)
    target = hass.states.get("sensor.b_target")
    assert target.state == "hold"
    assert "leaving until raised by hand" in target.attributes["trace"][9]
    assert covers.simple() == []


async def test_dawn_recipe_leaves_awnings_out(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """A blind that is down at dawn stays down; an awning that is in goes
    out once it's needed."""
    await hass.config.async_set_time_zone("Europe/Zurich")
    freezer.move_to(
        datetime(2026, 12, 9, 7, 35, tzinfo=dt_util.get_default_time_zone())
    )
    add_cover(hass, "cover.b", "closed", current_position=0)
    add_cover(hass, "cover.awning", "closed", current_position=0)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -7})
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.someone_home", "on")
    hass.states.async_set("binary_sensor.sun", "off")
    entry = await setup(
        {
            "rules": with_rows(recipe_row("keep_down_at_dawn")),
            "occupancy_sensors": ["binary_sensor.someone_home"],
        },
        [
            blind("cover.b", sun_sensor="binary_sensor.sun"),
            blind("cover.awning", kind="awning", sun_sensor="binary_sensor.sun"),
        ],
    )
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 5})
    hass.states.async_set("binary_sensor.sun", "on")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "hold"
    assert hass.states.get("sensor.awning_target").state == "shade"
