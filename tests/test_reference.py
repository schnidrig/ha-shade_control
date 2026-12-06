"""The default rule list reproduces the fixed engine of rounds 1-7.

1. Wind protection -> protected in every mode (manual included), even with
   the master switch off; when it clears, manual blinds stay, all others
   are re-sent.
2. manual -> never commanded; open / closed / shade -> that target.
3. auto: shade on and in season (or ignored) -> shade after the shade
   delay (if enabled); shade off -> open after the open delay (if
   enabled); out of season -> open; enable off during a pending delay ->
   act at once; shade unknown -> hold; season sensor unknown -> keep the
   season.
"""

from datetime import timedelta
import itertools

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.shade_control.engine import RuleMachine
from homeassistant.core import HomeAssistant

from .conftest import add_cover, blind, blind_of, wait_idle

COVER_ACTION = {
    # (kind, target) -> service
    ("blind", "open"): "open_cover",
    ("blind", "closed"): "close_cover",
    ("blind", "shade"): "stop_cover",  # default shade action: favourite position
    ("blind", "protected"): "open_cover",
    ("awning", "open"): "close_cover",
    ("awning", "closed"): "close_cover",
    ("awning", "shade"): "open_cover",  # default awning action: fully out
    ("awning", "protected"): "close_cover",
}


def reference(
    mode: str, shade: str, season: bool, wind: bool, ignore_season: bool
) -> str:
    """The fixed engine, without timing."""
    if wind:
        return "protected"
    if mode == "manual":
        return "hold"
    if mode in ("open", "closed", "shade"):
        return mode
    if not (season or ignore_season):
        return "open"
    if shade == "unavailable":
        return "hold"
    return "shade" if shade == "on" else "open"


async def test_matrix(hass: HomeAssistant, covers, setup) -> None:
    """Every mode x shade on/off/unavailable x season x wind x kind x
    ignore shading season, evaluated without delays (as a set mode does)."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.a", device_class="awning")
    add_cover(hass, "cover.g")
    hass.states.async_set("binary_sensor.shade", "off")
    hass.states.async_set("binary_sensor.wind", "off")
    hass.states.async_set("input_boolean.season", "on")
    entry = await setup(
        {
            "season_sensor": "input_boolean.season",
            "wind_sensors": ["binary_sensor.wind"],
            "wind_hold": 0,
        },
        [
            blind("cover.b", shade_sensor="binary_sensor.shade"),
            blind("cover.a", kind="awning", shade_sensor="binary_sensor.shade"),
            blind("cover.g", shade_sensor="binary_sensor.shade", ignore_season=True),
        ],
    )
    cases = itertools.product(
        ["manual", "open", "closed", "shade", "auto"],
        ["on", "off", "unavailable"],
        [True, False],
        [False, True],
    )
    for mode, shade, season, wind in cases:
        hass.states.async_set("binary_sensor.shade", shade)
        hass.states.async_set("input_boolean.season", "on" if season else "off")
        hass.states.async_set("binary_sensor.wind", "on" if wind else "off")
        await wait_idle(hass, entry)
        covers.clear()
        for cover, kind, ignore in (
            ("cover.b", "blind", False),
            ("cover.a", "awning", False),
            ("cover.g", "blind", True),
        ):
            b = blind_of(entry, cover)
            b.machines = [RuleMachine() for _ in b.rules]  # fresh, deterministic
            b.set_mode(mode)
            await wait_idle(hass, entry)
            expected = reference(mode, shade, season, wind, ignore)
            case = f"{cover} mode={mode} shade={shade} season={season} wind={wind}"
            assert b.target == expected, f"{case} {b.trace()} {b.override}"
            sent = [c.service for c in covers.calls if c.entity_id == cover]
            if expected == "hold":
                assert sent == [], case
            else:
                assert sent == [COVER_ACTION[(kind, expected)]], case


async def test_wind_overrides_master_off_and_manual(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.m")
    add_cover(hass, "cover.x")
    hass.states.async_set("binary_sensor.wind", "off")
    entry = await setup(
        {"wind_sensors": ["binary_sensor.wind"], "wind_hold": 10},
        [blind("cover.m"), blind("cover.x")],
    )
    blind_of(entry, "cover.m").set_mode("manual")
    blind_of(entry, "cover.x").set_mode("closed")
    entry.runtime_data.set_master(False)
    await wait_idle(hass, entry)
    covers.clear()
    hass.states.async_set("binary_sensor.wind", "on")
    await wait_idle(hass, entry)
    assert sorted(covers.simple()) == [
        ("open_cover", "cover.m"),
        ("open_cover", "cover.x"),
    ]
    protection = hass.states.get("binary_sensor.shade_control_wind_protection")
    assert protection.state == "on"
    # A status, not a safety alarm (those show among the security entities)
    assert "device_class" not in protection.attributes


async def test_wind_clears_after_hold_and_resends(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.m")
    add_cover(hass, "cover.x")
    hass.states.async_set("binary_sensor.wind", "off")
    entry = await setup(
        {"wind_sensors": ["binary_sensor.wind"], "wind_hold": 10},
        [blind("cover.m"), blind("cover.x")],
    )
    blind_of(entry, "cover.m").set_mode("manual")
    hass.states.async_set("binary_sensor.wind", "on")
    await wait_idle(hass, entry)
    # A mode change during protection is stored and applies afterwards
    blind_of(entry, "cover.x").set_mode("closed")
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.x").target == "protected"
    covers.clear()
    hass.states.async_set("binary_sensor.wind", "off")
    await wait_idle(hass, entry)
    assert covers.simple() == []  # hold time
    assert hass.states.get("binary_sensor.shade_control_wind_protection").state == "on"
    freezer.tick(timedelta(minutes=10, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.x")]  # manual stays
    assert hass.states.get("binary_sensor.shade_control_wind_protection").state == "off"


async def test_extra_wind_sensor_per_blind(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.a", device_class="awning")
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.terrace_wind", "off")
    entry = await setup(
        {"wind_hold": 0},
        [
            blind(
                "cover.a",
                kind="awning",
                extra_wind_sensors=["binary_sensor.terrace_wind"],
            ),
            blind("cover.b"),
        ],
    )
    blind_of(entry, "cover.a").set_mode("shade")
    await wait_idle(hass, entry)
    covers.clear()
    hass.states.async_set("binary_sensor.terrace_wind", "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.a")]
    assert blind_of(entry, "cover.b").target == "open"
    covers.clear()
    hass.states.async_set("binary_sensor.terrace_wind", "off")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.a")]  # shade again, re-sent


ENABLE = ["on", "off", "unavailable", None]


@pytest.mark.parametrize("enable", ENABLE)
async def test_shade_delay_and_its_enable(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory, enable
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "off")
    extra = {}
    if enable is not None:
        hass.states.async_set("binary_sensor.desk", enable)
        extra["shade_delay_enable"] = "binary_sensor.desk"
    entry = await setup(
        {"shade_delay": 5, "open_delay": 0},
        [blind("cover.b", shade_sensor="binary_sensor.shade", **extra)],
    )
    covers.clear()
    hass.states.async_set("binary_sensor.shade", "on")
    await wait_idle(hass, entry)
    if enable == "off":  # delay not enabled: at once
        assert covers.simple() == [("stop_cover", "cover.b")]
        return
    assert covers.simple() == []
    b = blind_of(entry, "cover.b")
    assert b.pending_until() is not None
    if enable == "on":  # turning the enable off during the delay: at once
        hass.states.async_set("binary_sensor.desk", "off")
        await wait_idle(hass, entry)
        assert covers.simple() == [("stop_cover", "cover.b")]
        return
    freezer.tick(timedelta(minutes=5, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("stop_cover", "cover.b")]


@pytest.mark.parametrize("enable", ENABLE)
async def test_open_delay_and_its_enable(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory, enable
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "on")
    extra = {}
    if enable is not None:
        hass.states.async_set("binary_sensor.geometry", enable)
        extra["open_delay_enable"] = "binary_sensor.geometry"
    entry = await setup(
        {"open_delay": 15},
        [blind("cover.b", shade_sensor="binary_sensor.shade", **extra)],
    )
    assert covers.simple() == [("stop_cover", "cover.b")]
    covers.clear()
    hass.states.async_set("binary_sensor.shade", "off")
    await wait_idle(hass, entry)
    if enable == "off":
        assert covers.simple() == [("open_cover", "cover.b")]
        return
    assert covers.simple() == []
    assert hass.states.get("sensor.b_target").attributes["pending_until"] is not None
    if enable == "on":  # geometry ends during the delay: open at once
        hass.states.async_set("binary_sensor.geometry", "off")
        await wait_idle(hass, entry)
        assert covers.simple() == [("open_cover", "cover.b")]
        return
    # Clouds pass: back to shade without a command
    hass.states.async_set("binary_sensor.shade", "on")
    await wait_idle(hass, entry)
    hass.states.async_set("binary_sensor.shade", "off")
    await wait_idle(hass, entry)
    freezer.tick(timedelta(minutes=14))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == []
    freezer.tick(timedelta(minutes=1, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_out_of_season_opens_at_once_and_unknown_keeps(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "on")
    hass.states.async_set("sensor.mean_temp", "19.5")  # in season, not hot
    entry = await setup(
        {
            "season_sensor": "sensor.mean_temp",
            "season_threshold": 16,
            "season_hysteresis": 1,
            "open_delay": 15,
        },
        [blind("cover.b", shade_sensor="binary_sensor.shade")],
    )
    assert covers.simple() == [("stop_cover", "cover.b")]
    covers.clear()
    hass.states.async_set("sensor.mean_temp", "15.5")
    await wait_idle(hass, entry)
    assert covers.simple() == []
    hass.states.async_set("sensor.mean_temp", "unavailable")
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.shade_control_shading_season").state == "on"
    hass.states.async_set("sensor.mean_temp", "14.9")
    await wait_idle(hass, entry)
    # The open delay still applies: the sun rule is leaving
    assert hass.states.get("binary_sensor.shade_control_shading_season").state == "off"


async def test_shade_unknown_holds(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "on")
    entry = await setup({}, [blind("cover.b", shade_sensor="binary_sensor.shade")])
    covers.clear()
    hass.states.async_set("binary_sensor.shade", "unavailable")
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.b").target == "shade"
    assert covers.simple() == []
    blind_of(entry, "cover.b").resend()
    await wait_idle(hass, entry)
    assert covers.simple() == [("stop_cover", "cover.b")]


async def test_any_row_can_use_the_blind_delays_and_ignore_season(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Blind delays and "ignore shading season" aren't tied to the sun row."""
    add_cover(hass, "cover.b", state="open", current_position=100)
    hass.states.async_set("binary_sensor.season", "off")
    hass.states.async_set("input_boolean.warm", "off")
    rules = [
        {
            "id": "warm",
            "name": "In season: closed",
            "blind_conditions": ["season"],
            "conditions": [
                {"condition": "state", "entity_id": "input_boolean.warm", "state": "on"}
            ],
            "target": "closed",
            "blind_delays": True,
        },
        {"id": "rest", "name": "Otherwise hold", "target": "hold"},
    ]
    entry = await setup(
        {"season_sensor": "binary_sensor.season", "shade_delay": 5, "rules": rules},
        [blind("cover.b", ignore_season=True)],
    )
    covers.clear()
    hass.states.async_set("input_boolean.warm", "on")
    await wait_idle(hass, entry)
    # Out of season, but this blind ignores it: the row waits the shade delay
    assert covers.simple() == []
    assert blind_of(entry, "cover.b").pending_until() is not None
    freezer.tick(timedelta(minutes=5, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
