"""The season select: both seasons as the sensors say, or set by hand
(docs/wind-and-season.md)."""

import pytest

from homeassistant.core import Context, HomeAssistant

from .conftest import add_cover, blind, blind_of, wait_idle

SELECT = "select.shade_control_season"
SEASON = "binary_sensor.shade_control_shading_season"
HOT = "binary_sensor.shade_control_hot_season"


async def _select(hass: HomeAssistant, entry, option: str) -> None:
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": SELECT, "option": option},
        blocking=True,
    )
    await wait_idle(hass, entry)


def _states(hass: HomeAssistant) -> tuple[str, str]:
    return hass.states.get(SEASON).state, hass.states.get(HOT).state


@pytest.mark.parametrize("temperature", ["5", "17", "25"])
async def test_options_override_the_sensor(
    hass: HomeAssistant, covers, setup, temperature: str
) -> None:
    """Each option sets both seasons, whatever the temperature; the delays
    are skipped. Automatic: as the sensor says."""
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.sun", "on")
    hass.states.async_set("sensor.mean", temperature)
    entry = await setup(
        {"season_sensor": "sensor.mean", "shade_delay": 5, "open_delay": 30},
        [blind("cover.b", sun_sensor="binary_sensor.sun")],
    )
    automatic = _states(hass)
    assert hass.states.get(SELECT).state == "auto"
    for option, seasons, rule in (
        ("heat", ("on", "on"), "heat"),
        ("no_shading", ("off", "off"), "default"),
        ("shading", ("on", "off"), "sun"),
    ):
        await _select(hass, entry, option)
        assert hass.states.get(SELECT).state == option
        assert _states(hass) == seasons
        assert blind_of(entry, "cover.b").decision.rule["id"] == rule
        for entity_id, state in zip((SEASON, HOT), automatic, strict=True):
            attributes = hass.states.get(entity_id).attributes
            assert attributes["overridden"] is True
            assert attributes["automatic"] == state
    await _select(hass, entry, "auto")
    assert _states(hass) == automatic
    assert hass.states.get(HOT).attributes["overridden"] is False


async def test_sensor_followed_underneath(hass: HomeAssistant, covers, setup) -> None:
    """The sensor moves nothing while overridden, but is still followed,
    hysteresis included."""
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.sun", "on")
    hass.states.async_set("sensor.mean", "18")
    entry = await setup(
        {"season_sensor": "sensor.mean"},
        [blind("cover.b", sun_sensor="binary_sensor.sun")],
    )
    await _select(hass, entry, "no_shading")
    covers.clear()
    for value in ("20", "19.5"):
        hass.states.async_set("sensor.mean", value)
        await wait_idle(hass, entry)
    assert covers.calls == []
    assert _states(hass) == ("off", "off")
    assert hass.states.get(HOT).attributes["automatic"] == "on"
    await _select(hass, entry, "auto")
    assert _states(hass) == ("on", "on")


async def test_without_a_sensor_and_kept_across_a_reload(
    hass: HomeAssistant, covers, setup
) -> None:
    """Works without sensors; the choice is stored."""
    add_cover(hass, "cover.b")
    entry = await setup(blinds=[blind("cover.b")])
    await _select(hass, entry, "heat")
    assert _states(hass) == ("on", "on")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    assert hass.states.get(SELECT).state == "heat"
    assert _states(hass) == ("on", "on")
    await _select(hass, entry, "auto")
    assert _states(hass) == ("on", "off")


async def test_manual_override_and_modes_stay(
    hass: HomeAssistant, covers, setup
) -> None:
    """A mode set by hand stays. A manual override lasts until the target
    changes, as always. A blind that ignores the shading season still
    shades."""
    for name in ("hand", "mode", "ignore"):
        add_cover(hass, f"cover.{name}")
    hass.states.async_set("binary_sensor.sun", "on")
    entry = await setup(
        {},
        [
            blind("cover.hand", sun_sensor="binary_sensor.sun"),
            blind("cover.mode", sun_sensor="binary_sensor.sun"),
            blind("cover.ignore", sun_sensor="binary_sensor.sun", ignore_season=True),
        ],
    )
    blind_of(entry, "cover.mode").set_mode("closed")
    await wait_idle(hass, entry)
    hand = hass.states.get("cover.hand")
    hass.states.async_set(
        "cover.hand",
        "open",
        {**hand.attributes, "current_position": 55},
        context=Context(user_id="abc"),
    )
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.hand").override.active
    covers.clear()
    # Shade before and after: the target is the same
    await _select(hass, entry, "heat")
    assert blind_of(entry, "cover.hand").override.active
    assert "cover.hand" not in {c.entity_id for c in covers.calls}
    await _select(hass, entry, "no_shading")
    assert not blind_of(entry, "cover.hand").override.active
    assert ("open_cover", "cover.hand") in covers.simple()
    assert "cover.mode" not in {c.entity_id for c in covers.calls}
    assert blind_of(entry, "cover.ignore").decision.rule["id"] == "sun"


async def test_blind_actions_for_all(hass: HomeAssistant, covers, setup) -> None:
    """set_mode and resend for every entity leave the season alone."""
    add_cover(hass, "cover.b")
    entry = await setup(blinds=[blind("cover.b")])
    for action, data in (("set_mode", {"mode": "closed"}), ("resend", {})):
        await hass.services.async_call(
            "shade_control", action, {"entity_id": "all", **data}, blocking=True
        )
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.b").mode == "closed"
    assert hass.states.get(SELECT).state == "auto"
