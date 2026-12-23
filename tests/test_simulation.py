"""The target "simulation": the rows below decide, nothing is sent. The
default list's master row has it."""

from custom_components.shade_control.engine import (
    RuleInput,
    RuleMachine,
    decide,
)
from homeassistant.core import Context, HomeAssistant

from .conftest import FEATURES, add_cover, blind, blind_of, wait_idle
from .test_latch import move, night, sun, target, trace

USER = Context(user_id="abc")
SUN = "binary_sensor.shade"


def machines(conds):
    result = []
    for cond in conds:
        machine = RuleMachine()
        machine.update(None, RuleInput(cond), immediate=True)
        result.append(machine)
    return result


def row(id_, target):
    return {"id": id_, "target": target}


def test_decide_goes_on_below_a_simulation_row() -> None:
    rules = [row("p", "protected"), row("s", "simulation"), row("c", "closed")]
    # The simulation row applies: the row below decides, simulated
    d = decide(rules, machines([False, True, True]), [False, True, True])
    assert (d.target, d.index, d.simulation) == ("closed", 2, (1, rules[1]))
    # A row above it wins: not simulated
    d = decide(rules, machines([True, True, True]), [True, True, True])
    assert (d.target, d.simulation) == ("protected", None)
    # The simulation row doesn't apply: live
    d = decide(rules, machines([False, False, True]), [False, False, True])
    assert (d.target, d.simulation) == ("closed", None)
    # Unknown: simulated (the cautious side), and not a hold
    d = decide(rules, machines([False, None, True]), [False, None, True])
    assert (d.target, d.simulation) == ("closed", (1, rules[1]))
    # Nothing below applies: hold, simulated
    d = decide(rules, machines([False, True, False]), [False, True, False])
    assert (d.target, d.index, d.simulation) == ("hold", None, (1, rules[1]))


def test_decide_first_simulation_row_counts() -> None:
    rules = [row("s1", "simulation"), row("s2", "simulation"), row("o", "open")]
    d = decide(rules, machines([True, True, True]), [True, True, True])
    assert (d.target, d.simulation) == ("open", (0, rules[0]))


async def master_off(hass, covers, setup):
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup({"open_delay": 0}, [blind("cover.b", sun_sensor=SUN)])
    await switch(hass, entry, False)
    covers.clear()
    return entry


async def switch(hass, entry, on):
    await hass.services.async_call(
        "switch",
        "turn_on" if on else "turn_off",
        {"entity_id": "switch.shade_control_automation"},
        blocking=True,
    )
    await wait_idle(hass, entry)


async def test_master_off_simulates(hass: HomeAssistant, covers, setup) -> None:
    entry = await master_off(hass, covers, setup)
    state = hass.states.get("sensor.b_target")
    assert state.state == "open_simulation"
    assert state.attributes["simulation"] == "3. Master switch off"
    assert state.attributes["rule"] == "12. Otherwise open"
    assert "3. Master switch off: active (simulation)" in state.attributes["trace"]
    # The rows behind the trace, in its order (without their ids)
    rows = state.attributes["rows"]
    assert len(rows) == len(state.attributes["trace"])
    assert rows[2]["target"] == "simulation"
    assert rows[2]["blind_conditions"] == ["master_off"]
    assert "id" not in rows[2]
    # The sun comes: shade would be sent, once
    hass.states.async_set(SUN, "on")
    await wait_idle(hass, entry)
    state = hass.states.get("sensor.b_target")
    assert state.state == "shade_simulation"
    assert state.attributes["reason"] == (
        "would be sent (simulation: 3. Master switch off)"
    )
    blind_of(entry, "cover.b").refresh()
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").attributes["reason"] == (
        "unchanged (simulation: 3. Master switch off)"
    )
    # A mode set by hand: recorded, not sent
    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "closed_simulation"
    assert covers.simple() == []
    # On: the target is sent
    await switch(hass, entry, True)
    assert hass.states.get("sensor.b_target").state == "closed"
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_hand_moves_count_and_switching_on_ends_the_override(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await master_off(hass, covers, setup)
    hass.states.async_set(
        "cover.b",
        "closed",
        {"supported_features": FEATURES, "current_position": 0},
        context=USER,
    )
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"
    assert hass.states.get("sensor.b_target").state == "hold_simulation"
    # On: the override ends and the target is sent
    await switch(hass, entry, True)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_protection_above_still_acts(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.wind", "off")
    entry = await setup(
        {"wind_sensors": ["binary_sensor.wind"], "wind_hold": 0},
        [blind("cover.b")],
    )
    await switch(hass, entry, False)
    covers.clear()
    hass.states.async_set("binary_sensor.wind", "on")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "protected"
    assert covers.simple() == [("open_cover", "cover.b")]
    # Wind clears: back to the simulation, nothing sent (protection's
    # target change ended the override, as it would live)
    covers.clear()
    hass.states.async_set("binary_sensor.wind", "off")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "open_simulation"
    assert covers.simple() == []


async def test_row_above_the_master_row_sends(
    hass: HomeAssistant, covers, setup
) -> None:
    """The master row is the gate: a row above it acts with the switch
    off (only protection used to)."""
    add_cover(hass, "cover.b")
    hass.states.async_set("input_boolean.closed", "off")
    closed = {
        "id": "closed",
        "conditions": [
            {
                "condition": "state",
                "entity_id": "input_boolean.closed",
                "state": "on",
            }
        ],
        "target": "closed",
    }
    master = {
        "id": "master",
        "blind_conditions": ["master_off"],
        "target": "simulation",
    }
    entry = await setup({"rules": [closed, master]}, [blind("cover.b")])
    covers.clear()
    await switch(hass, entry, False)
    hass.states.async_set("input_boolean.closed", "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_own_simulation_row(hass: HomeAssistant, covers, setup) -> None:
    """Any condition can start a simulation, with the switch on."""
    add_cover(hass, "cover.b")
    hass.states.async_set("input_boolean.try", "on")
    hass.states.async_set(SUN, "off")
    try_row = {
        "id": "try",
        "conditions": [
            {"condition": "state", "entity_id": "input_boolean.try", "state": "on"}
        ],
        "target": "simulation",
    }
    sun_row = {"id": "sun", "blind_conditions": ["sun"], "target": "shade"}
    entry = await setup(
        {"rules": [try_row, sun_row, row("open", "open")], "open_delay": 0},
        [blind("cover.b", sun_sensor=SUN)],
    )
    covers.clear()
    hass.states.async_set(SUN, "on")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "shade_simulation"
    assert covers.simple() == []
    # The simulation ends: the target is sent
    hass.states.async_set("input_boolean.try", "off")
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "shade"
    assert covers.simple() == [("stop_cover", "cover.b")]


async def test_latch_released_by_hand_during_simulation(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await night(hass, covers, setup)
    move(hass, 40)
    await wait_idle(hass, entry)
    entry.runtime_data.set_master(False)
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "leaving until raised by hand"
    assert target(hass).state == "hold_simulation"
    # Raised by hand: the latch ends, the rules decide (simulated)
    move(hass, 60)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "inactive"
    assert target(hass).state == "open_simulation"
    assert covers.simple() == []


async def test_new_installation_starts_simulated(
    hass: HomeAssistant, covers, setup
) -> None:
    """Nothing stored yet: the master switch starts off and nothing moves."""
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup(
        {"open_delay": 0}, [blind("cover.b", sun_sensor=SUN)], new_installation=True
    )
    assert hass.states.get("switch.shade_control_automation").state == "off"
    assert hass.states.get("sensor.b_target").state == "open_simulation"
    assert covers.simple() == []
    # Turned on: the target is sent
    await switch(hass, entry, True)
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_existing_installation_keeps_master_switch(
    hass: HomeAssistant, covers, hass_storage, setup
) -> None:
    """Stored state without the master switch (older versions): on."""
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup(
        {"open_delay": 0}, [blind("cover.b", sun_sensor=SUN)], new_installation=True
    )
    await switch(hass, entry, True)
    # Restarted with a store that has no "master": on
    key = f"shade_control.{entry.entry_id}"
    await hass.config_entries.async_unload(entry.entry_id)
    hass_storage[key]["data"].pop("master")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await wait_idle(hass, entry)
    assert hass.states.get("switch.shade_control_automation").state == "on"
    # Turned off and restarted: stays off
    await switch(hass, entry, False)
    await hass.config_entries.async_unload(entry.entry_id)
    assert hass_storage[key]["data"]["master"] is False
    assert await hass.config_entries.async_setup(entry.entry_id)
    await wait_idle(hass, entry)
    assert hass.states.get("switch.shade_control_automation").state == "off"
