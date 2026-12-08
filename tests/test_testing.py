"""Test mode: a blind's inputs set by hand, simulated or executed
(docs/testing.md)."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.shade_control.testing import (
    TestInputs,
    describe_command,
    from_form,
)
from homeassistant.core import Context, HomeAssistant

from .conftest import add_cover, blind, blind_of, wait_idle

SUN = "binary_sensor.sun"
OPTIONS = {"shade_action": "position", "shade_position": 30}


async def _setup(hass: HomeAssistant, setup, **options):
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup({**OPTIONS, **options}, [blind("cover.b", sun_sensor=SUN)])
    return entry, blind_of(entry, "cover.b")


def test_from_form() -> None:
    """Live answers are left out; numbers and forced rows are kept."""
    test = from_form(
        {
            "execute": True,
            "inputs": {
                "sun": "unknown",
                "season": "off",
                "wind": "live",
                "mode": "shade",
                "profile_angle": 35,
                "open_limit": None,
            },
            "rows": {"rows_on": ["a"], "rows_off": ["b"]},
        }
    )
    assert test.values == {
        "sun": None,
        "season": False,
        "mode": "shade",
        "profile_angle": 35.0,
    }
    assert test.rows == {"a": True, "b": False}
    assert test.execute and not test.skip_delays
    with pytest.raises(ValueError):
        from_form({"rows": {"rows_on": ["a"], "rows_off": ["a"]}})


async def test_simulate_sends_nothing(hass: HomeAssistant, covers, setup) -> None:
    """A simulation shows the target, the row and the command, and leaves
    the blind as it was."""
    entry, b = await _setup(hass, setup)
    covers.clear()
    before = (b.target, b.last_command, [m.state for m in b.machines], b.reason)
    result = b.simulate(TestInputs({"sun": True}))
    assert result.target == "shade"
    assert result.decision.rule["id"] == "sun"
    assert result.command == "set_cover_position (position 30)"
    assert result.sent
    await wait_idle(hass, entry)
    assert covers.calls == []
    assert before == (b.target, b.last_command, [m.state for m in b.machines], b.reason)
    assert b.test is None


async def test_simulate_heat_and_unknown(hass: HomeAssistant, covers, setup) -> None:
    """The heat row's own shade action; an unknown sun sensor holds."""
    _, b = await _setup(hass, setup)
    result = b.simulate(TestInputs({"sun": True, "hot": True}))
    assert result.decision.rule["id"] == "heat"
    assert result.command == (
        "close_cover, then set_cover_tilt_position (tilt_position 0)"
    )
    result = b.simulate(TestInputs({"sun": None}))
    assert result.target == "hold"
    assert result.command is None


async def test_simulate_delays_and_forced_rows(
    hass: HomeAssistant, covers, setup
) -> None:
    """Waits count from the blind's current state unless skipped; a forced
    row is marked in the trace."""
    hass.states.async_set(SUN, "on")
    entry, b = await _setup(hass, setup)
    hass.states.async_set(SUN, "on")
    await wait_idle(hass, entry)
    assert b.target == "shade"
    # Off: the sun row keeps for the open delay
    result = b.simulate(TestInputs({"sun": False}))
    assert result.target == "shade"
    assert any("sun" in line.lower() and "leaving" in line for line in result.trace)
    result = b.simulate(TestInputs({"sun": False}, skip_delays=True))
    assert result.target == "open"
    # Forcing a row
    result = b.simulate(TestInputs(rows={"mode_manual": True}))
    assert result.target == "hold"
    assert "(test: true)" in result.trace[4]
    # Unchanged: the command is shown but not sent
    result = b.simulate(TestInputs())
    assert result.command == "set_cover_position (position 30)"
    assert not result.sent and result.reason == "unchanged"


async def test_simulate_wind_off(hass: HomeAssistant, covers, setup) -> None:
    """In a simulation real wind can be switched off; executed, it can't."""
    hass.states.async_set("binary_sensor.wind", "on")
    entry, b = await _setup(hass, setup, wind_sensors=["binary_sensor.wind"])
    assert b.target == "protected"
    assert b.simulate(TestInputs({"wind": False})).target == "open"
    covers.clear()
    b.start_test(TestInputs({"wind": False, "sun": True}, execute=True))
    await wait_idle(hass, entry)
    assert b.target == "protected"
    b.stop_test()


async def test_execute(hass: HomeAssistant, covers, setup) -> None:
    """Executed: commands go out; the end re-sends the real target."""
    entry, b = await _setup(hass, setup)
    covers.clear()
    result = b.start_test(TestInputs({"sun": True}, execute=True))
    assert result.sent and result.until is not None
    await wait_idle(hass, entry)
    assert [(c.service, c.data) for c in covers.calls] == [
        ("set_cover_position", {"position": 30})
    ]
    attrs = hass.states.get("sensor.b_target").attributes
    assert attrs["test"]["inputs"] == {"sun": True}
    # A change sends only what changed
    covers.clear()
    b.start_test(TestInputs({"sun": True}, execute=True))
    await wait_idle(hass, entry)
    assert covers.calls == []
    b.start_test(TestInputs({"mode": "closed"}, execute=True))
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
    assert b.mode == "auto"  # the real mode is kept
    # The end: real inputs, real target re-sent
    covers.clear()
    b.stop_test()
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]
    assert "test" not in hass.states.get("sensor.b_target").attributes


async def test_execute_no_override(hass: HomeAssistant, covers, setup) -> None:
    """A move by hand during an executed test starts no override."""
    entry, b = await _setup(hass, setup)
    b.start_test(TestInputs({"sun": True}, execute=True))
    await wait_idle(hass, entry)
    hass.states.async_set(
        "cover.b",
        "open",
        {"supported_features": 143, "current_position": 80},
        context=Context(user_id="someone"),
    )
    await wait_idle(hass, entry)
    assert not b.override.active
    b.stop_test()


async def test_execute_times_out(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """An executed test ends by itself 30 minutes after its last change."""
    entry, b = await _setup(hass, setup)
    b.start_test(TestInputs({"sun": True}, execute=True))
    await wait_idle(hass, entry)
    covers.clear()
    freezer.tick(timedelta(minutes=30, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert b.test is None
    assert covers.simple() == [("open_cover", "cover.b")]


def test_describe_command() -> None:
    assert describe_command(None) is None


async def _flow_to_test(hass: HomeAssistant, entry) -> str:
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    fid = flow["flow_id"]
    flow = await hass.config_entries.options.async_configure(
        fid, {"next_step_id": "test"}
    )
    assert flow["step_id"] == "test"
    b = blind_of(entry, "cover.b")
    flow = await hass.config_entries.options.async_configure(fid, {"blind": b.id})
    assert flow["step_id"] == "test_inputs"
    assert "Current sensor values" in flow["description_placeholders"]["live"]
    # Before any test: what the rows give with the current values
    result = flow["description_placeholders"]["result"]
    assert result.startswith("Set the inputs you want to change")
    assert "**With the current values:**" in result
    assert "1. Wind protection" in result
    return fid


def _answers(execute: bool = False, end: bool = False, **inputs) -> dict:
    return {
        "execute": execute,
        "skip_delays": False,
        "end": end,
        "inputs": {"sun": "live", **inputs},
        "rows": {},
    }


async def test_flow(hass: HomeAssistant, covers, setup) -> None:
    """The options flow: simulate, execute, end."""
    entry, b = await _setup(hass, setup)
    fid = await _flow_to_test(hass, entry)
    configure = hass.config_entries.options.async_configure
    covers.clear()
    flow = await configure(fid, _answers(sun="on"))
    assert "Simulated" in flow["description_placeholders"]["result"]
    assert (
        "set_cover_position (position 30)"
        in (flow["description_placeholders"]["result"])
    )
    await wait_idle(hass, entry)
    assert covers.calls == []
    flow = await configure(fid, _answers(execute=True, sun="on"))
    assert "Executed" in flow["description_placeholders"]["result"]
    # Live shows the real inputs, not the test's
    assert "sun sensor off" in flow["description_placeholders"]["live"]
    await wait_idle(hass, entry)
    assert covers.simple() == [("set_cover_position", "cover.b")]
    # A row forced both ways
    answers = _answers(execute=True, sun="on")
    answers["rows"] = {"rows_on": ["sun"], "rows_off": ["sun"]}
    flow = await configure(fid, answers)
    assert flow["errors"] == {"base": "test_rows_both"}
    covers.clear()
    flow = await configure(fid, _answers(end=True))
    assert flow["step_id"] == "init"
    await wait_idle(hass, entry)
    assert b.test is None
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_flow_closed_ends_test(hass: HomeAssistant, covers, setup) -> None:
    """Closing the dialog ends an executed test."""
    entry, b = await _setup(hass, setup)
    fid = await _flow_to_test(hass, entry)
    await hass.config_entries.options.async_configure(
        fid, _answers(execute=True, sun="on")
    )
    await wait_idle(hass, entry)
    assert b.test is not None
    hass.config_entries.options.async_abort(fid)
    await wait_idle(hass, entry)
    assert b.test is None


async def test_angle_and_limit_without_sensors(
    hass: HomeAssistant, covers, setup
) -> None:
    """A blind without profile-angle or open-limit sensor can still test
    both values; an awning, which uses neither, isn't asked."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.a", device_class="awning")
    entry = await setup({}, [blind("cover.b"), blind("cover.a", kind="awning")])
    configure = hass.config_entries.options.async_configure

    async def inputs(cover: str) -> set[str]:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        await configure(flow["flow_id"], {"next_step_id": "test"})
        flow = await configure(flow["flow_id"], {"blind": blind_of(entry, cover).id})
        section = flow["data_schema"].schema["inputs"]
        return {str(k) for k in section.schema.schema}

    assert {"profile_angle", "open_limit"} <= await inputs("cover.b")
    assert not {"profile_angle", "open_limit"} & await inputs("cover.a")


async def test_skip_delays_also_skips_tilt_and_lift_pacing(
    hass: HomeAssistant, covers, setup
) -> None:
    """An executed test with "skip waits and keeps" re-tilts and follows
    the open limit at once; without it the intervals apply as usual."""
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup(
        {"shade_action": "tilt", "tilt_mode": "block_sun", "lift_mode": "open_limit"},
        [
            blind(
                "cover.b",
                sun_sensor=SUN,
                profile_sensor="sensor.profile",
                open_limit_sensor="sensor.limit",
            )
        ],
    )
    b = blind_of(entry, "cover.b")

    async def run(skip: bool, **values: float) -> list:
        covers.clear()
        b.start_test(TestInputs({"sun": True, **values}, {}, True, skip))
        await wait_idle(hass, entry)
        return [(c.service, c.data) for c in covers.calls]

    for skip in (False, True):
        await run(skip, profile_angle=10, open_limit=50)
        tilt = await run(skip, profile_angle=30, open_limit=50)
        lift = await run(skip, profile_angle=30, open_limit=20)
        if skip:
            # 61 %, rounded down to the 5 % step
            assert tilt == [("set_cover_tilt_position", {"tilt_position": 60})]
            assert lift[0] == ("set_cover_position", {"position": 20})
        else:
            assert tilt == [] and lift == []
        b.stop_test()
        await wait_idle(hass, entry)
