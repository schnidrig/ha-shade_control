"""The hot season, the default heat row, and the blind conditions with both
forms (docs/rules.md, docs/wind-and-season.md)."""

from homeassistant.core import HomeAssistant

from .conftest import add_cover, blind, blind_of, wait_idle

HOT = "binary_sensor.shade_control_hot_season"


async def test_hot_season_from_the_season_temperature(
    hass: HomeAssistant, covers, setup
) -> None:
    """Without its own sensor, the hot season follows a numeric season
    sensor: hot from 20 °C, no longer below 19 °C. The heat row then closes
    blind and slats fully where the sun shines in; awnings go fully out."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.a", device_class="awning")
    hass.states.async_set("binary_sensor.shade", "on")
    hass.states.async_set("sensor.mean_temp", "19.5")
    entry = await setup(
        {"season_sensor": "sensor.mean_temp"},
        [
            blind("cover.b", sun_sensor="binary_sensor.shade"),
            blind("cover.a", kind="awning", sun_sensor="binary_sensor.shade"),
        ],
    )
    assert hass.states.get(HOT).state == "off"
    assert blind_of(entry, "cover.b").decision.rule["id"] == "sun"
    covers.clear()
    hass.states.async_set("sensor.mean_temp", "20")
    await wait_idle(hass, entry)
    assert hass.states.get(HOT).state == "on"
    assert blind_of(entry, "cover.b").decision.rule["id"] == "heat"
    # The awning stays fully out (as with the default awning action)
    assert blind_of(entry, "cover.a").decision.rule["id"] == "heat"
    assert ("close_cover", "cover.a") not in covers.simple()
    calls = [(c.service, c.entity_id, c.data) for c in covers.calls]
    assert ("close_cover", "cover.b") in covers.simple()
    tilt = [d for s, e, d in calls if e == "cover.b" and s == "set_cover_tilt_position"]
    assert tilt and tilt[-1]["tilt_position"] == 0
    # Hysteresis: still hot at 19.2, not below 19
    hass.states.async_set("sensor.mean_temp", "19.2")
    await wait_idle(hass, entry)
    assert hass.states.get(HOT).state == "on"
    hass.states.async_set("sensor.mean_temp", "18.9")
    await wait_idle(hass, entry)
    assert hass.states.get(HOT).state == "off"
    # Unknown keeps the last state
    hass.states.async_set("sensor.mean_temp", "25")
    await wait_idle(hass, entry)
    hass.states.async_set("sensor.mean_temp", "unavailable")
    await wait_idle(hass, entry)
    assert hass.states.get(HOT).state == "on"


async def test_binary_season_is_never_hot(hass: HomeAssistant, covers, setup) -> None:
    """A binary season sensor says nothing about heat."""
    add_cover(hass, "cover.b")
    hass.states.async_set("input_boolean.season", "on")
    await setup({"season_sensor": "input_boolean.season"}, [blind("cover.b")])
    assert hass.states.get(HOT).state == "off"


async def test_hot_season_own_sensor(hass: HomeAssistant, covers, setup) -> None:
    """The hot season's own sensor, with its own threshold."""
    add_cover(hass, "cover.b")
    hass.states.async_set("input_boolean.season", "on")
    hass.states.async_set("sensor.max_forecast", "31")
    entry = await setup(
        {
            "season_sensor": "input_boolean.season",
            "hot_sensor": "sensor.max_forecast",
            "hot_threshold": 30,
        },
        [blind("cover.b")],
    )
    assert hass.states.get(HOT).state == "on"
    # The inputs behind the seasons, for the dashboard
    assert hass.states.get(HOT).attributes == {
        "overridden": False,
        "automatic": "on",
        "sensor": "sensor.max_forecast",
        "threshold": 30.0,
        "hysteresis": 1.0,
        "friendly_name": "Shade control Hot season",
    }
    season = hass.states.get("binary_sensor.shade_control_shading_season")
    assert season.attributes["sensor"] == "input_boolean.season"
    assert "threshold" not in season.attributes
    hass.states.async_set("sensor.max_forecast", "28.5")
    await wait_idle(hass, entry)
    assert hass.states.get(HOT).state == "off"


async def test_both_forms_and_modes(hass: HomeAssistant, covers, setup) -> None:
    """Every fact has both forms; a row's modes are any of them."""
    add_cover(hass, "cover.b")
    hass.states.async_set("input_boolean.season", "off")
    rows = [
        {"id": "w", "blind_conditions": ["not_wind", "master_on"], "target": "hold"},
        {"id": "s", "blind_conditions": ["not_season", "not_hot"], "target": "hold"},
        {"id": "m", "modes": ["auto", "shade"], "target": "hold"},
        {"id": "o", "modes": ["open"], "target": "hold"},
    ]
    entry = await setup(
        {"season_sensor": "input_boolean.season", "rules": rows},
        [blind("cover.b", ignore_season=True)],
    )
    b = blind_of(entry, "cover.b")
    # Ignore shading season: outside the season is still the real season
    assert b.conds == [True, True, True, False]
    hass.states.async_set("input_boolean.season", "on")
    await wait_idle(hass, entry)
    assert b.conds[1] is False
    b.set_mode("open")
    await wait_idle(hass, entry)
    assert b.conds[2:] == [False, True]
    entry.runtime_data.set_master(False)
    await wait_idle(hass, entry)
    assert b.conds[0] is False


def test_own_action_lifts_and_tilts_as_it_says() -> None:
    """A row's own shade action doesn't take the blind's open limit or
    block the sun; it uses them only if it sets them itself."""
    from custom_components.shade_control.rules import HEAT_ACTION
    from custom_components.shade_control.schema import shade_action

    settings = {
        "kind": "blind",
        "shade_action": "tilt",
        "lift_mode": "open_limit",
        "tilt_mode": "block_sun",
    }
    assert shade_action(settings).lift_mode == "open_limit"
    heat = shade_action(settings, HEAT_ACTION)
    assert (heat.lift_mode, heat.tilt_mode) == ("fixed", "fixed")
    assert (heat.position, heat.tilt) == (0, 0)
    own = shade_action(settings, {"shade_action": "tilt", "tilt_mode": "block_sun"})
    assert (own.lift_mode, own.tilt_mode) == ("fixed", "block_sun")


async def test_heat_closes_a_blind_that_follows_the_open_limit(
    hass: HomeAssistant, covers, setup
) -> None:
    """Heat closes fully, slats too, also a blind whose own shade action
    follows the open limit and blocks the sun."""
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "on")
    hass.states.async_set("input_boolean.hot", "on")
    hass.states.async_set("sensor.open_limit", "100")
    hass.states.async_set("sensor.profile", "30")
    entry = await setup(
        {"hot_sensor": "input_boolean.hot"},
        [
            blind(
                "cover.b",
                sun_sensor="binary_sensor.shade",
                shade_action="tilt",
                lift_mode="open_limit",
                open_limit_sensor="sensor.open_limit",
                tilt_mode="block_sun",
                profile_sensor="sensor.profile",
            )
        ],
    )
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.b").decision.rule["id"] == "heat"
    assert ("close_cover", "cover.b") in covers.simple()
    assert ("open_cover", "cover.b") not in covers.simple()
    tilt = [
        c.data["tilt_position"]
        for c in covers.calls
        if c.service == "set_cover_tilt_position"
    ]
    assert tilt and tilt[-1] == 0
