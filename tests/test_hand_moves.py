"""The last move by hand, on the override sensor: from where to where,
by whom, and what it led to."""

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant
from homeassistant.util import dt as dt_util

from .conftest import FEATURES, add_cover, blind, blind_of, wait_idle

USER = Context(user_id="abc")


def move(hass, state, pos, tilt=None, context=None):
    attributes = {"supported_features": FEATURES, "current_position": pos}
    if tilt is not None:
        attributes["current_tilt_position"] = tilt
    hass.states.async_set("cover.b", state, attributes, context=context)


def last_move(hass):
    return hass.states.get("binary_sensor.b_override").attributes.get("last_move")


async def started(hass, covers, setup, **settings):
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "off")
    entry = await setup(
        {"open_delay": 0},
        [blind("cover.b", sun_sensor="binary_sensor.shade", **settings)],
    )
    move(hass, "open", 100, context=USER)  # where it stands (a user's: not ours)
    await wait_idle(hass, entry)
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.b_override_reset"}, blocking=True
    )
    await wait_idle(hass, entry)
    covers.clear()
    return entry


async def test_a_remote_press_is_one_move(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    for state, pos in (("closing", 90), ("closing", 60), ("open", 40)):
        move(hass, state, pos)
        await wait_idle(hass, entry)
    found = last_move(hass)
    assert found["cause"] == "remote"
    assert found["from"]["position"] == 100
    assert found["to"] == {"state": "open", "position": 40, "tilt": None}
    assert found["outcome"] == "override_started"
    assert found["sent_back"] is False
    assert found["start"] <= found["end"]
    # The override keeps the move that started it
    assert hass.states.get("binary_sensor.b_override").attributes["move"] == found


async def test_a_small_nudge_is_recorded(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "open", 95)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert last_move(hass)["outcome"] == "below_minimum"
    assert last_move(hass)["to"]["position"] == 95


async def test_a_move_during_an_override(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "closed", 0, context=USER)
    await wait_idle(hass, entry)
    assert last_move(hass)["cause"] == "user"
    # (Without a context, it would be ours: the reset's open command is
    # still within its travel time)
    move(hass, "open", 50, context=Context(parent_id="automation"))
    await wait_idle(hass, entry)
    found = last_move(hass)
    assert (found["cause"], found["outcome"]) == ("automation", "override_on")
    assert (found["from"]["position"], found["to"]["position"]) == (0, 50)
    started_by = hass.states.get("binary_sensor.b_override").attributes["move"]
    assert (started_by["cause"], started_by["to"]["position"]) == ("user", 0)


async def test_own_moves_arent_recorded(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    before = last_move(hass)
    covers.update_state = False
    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    for state, pos in (("closing", 70), ("closing", 30), ("closed", 0)):
        move(hass, state, pos)
    await wait_idle(hass, entry)
    assert last_move(hass) == before


async def test_mode_manual_and_sent_back(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup, lowest_position=30)
    blind_of(entry, "cover.b").set_mode("manual")
    await wait_idle(hass, entry)
    covers.clear()
    covers.update_state = False
    move(hass, "closing", 50)
    move(hass, "closed", 0)
    await wait_idle(hass, entry)
    found = last_move(hass)
    assert found["outcome"] == "mode_manual"
    assert found["sent_back"] is True


async def test_last_move_survives_a_restart(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "open", 95)
    await wait_idle(hass, entry)
    found = last_move(hass)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    assert last_move(hass) == found


async def test_slats_turned_by_a_lift_dont_count(
    hass: HomeAssistant, covers, setup
) -> None:
    """A blind's slats turn fully whenever it lifts: a small lift counts by
    its position alone, a slat move (position moved < 3 %) by its tilt."""
    entry = await started(hass, covers, setup)
    # Slats open (no context, within the reset's travel time: ours)
    move(hass, "open", 100, 100)
    await wait_idle(hass, entry)
    # Down 5 %: the slats close first, while it moves
    for state, pos, tilt in (("closing", 100, 0), ("open", 95, 0)):
        move(hass, state, pos, tilt, context=USER)
        await wait_idle(hass, entry)
        assert hass.states.get("binary_sensor.b_override").state == "off"
    assert last_move(hass)["outcome"] == "below_minimum"
    # Only the slats (the position shifts a little): that counts
    move(hass, "open", 94, 0, context=USER)
    move(hass, "open", 96, 40, context=USER)
    await wait_idle(hass, entry)
    # (measured from where the lift left the slats: 0)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    move(hass, "opening", 96, 40, context=USER)
    move(hass, "open", 97, 80, context=USER)
    await wait_idle(hass, entry)
    assert last_move(hass)["outcome"] == "override_started"
    assert last_move(hass)["outcome"] == "override_started"


async def test_slat_steps_after_our_open_add_up(
    hass: HomeAssistant, covers, setup
) -> None:
    """Slat steps down by remote, right after shade_control's open: not
    ours (the slats go the other way), so they add up to an override. The
    last report before "open" can have the final position already."""
    entry = await started(hass, covers, setup)
    move(hass, "open", 100, 100)  # (ours: within the open's travel time)
    await wait_idle(hass, entry)
    for tilt in (90, 80, 70, 60):
        move(hass, "closing", 100, tilt + 10)
        move(hass, "open", 100, tilt)
        await wait_idle(hass, entry)
        assert hass.states.get("binary_sensor.b_override").state == "off"
    move(hass, "closing", 100, 59)
    move(hass, "closing", 100, 50)
    move(hass, "open", 100, 50)
    await wait_idle(hass, entry)
    assert last_move(hass)["outcome"] == "override_started"


async def quiet(hass, entry, freezer, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())
    await wait_idle(hass, entry)


@pytest.mark.real_move_quiet
async def test_a_correction_is_the_same_move(
    hass: HomeAssistant, covers, setup, freezer
) -> None:
    """The wheel stops 25 % down; corrected 2 s later to 10 % down: one
    move of 10 %, judged once no change came for 5 s."""
    entry = await started(hass, covers, setup)
    await quiet(hass, entry, freezer, 130)  # past the reset's travel time
    before = last_move(hass)
    for state, pos in (("closing", 90), ("open", 75)):
        move(hass, state, pos)
    await wait_idle(hass, entry)
    await quiet(hass, entry, freezer, 2)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert last_move(hass) == before
    for state, pos in (("opening", 80), ("open", 90)):
        move(hass, state, pos)
    await wait_idle(hass, entry)
    await quiet(hass, entry, freezer, 4)
    assert last_move(hass) == before  # 4 s after the correction: going on
    await quiet(hass, entry, freezer, 2)
    found = last_move(hass)
    assert (found["from"]["position"], found["to"]["position"]) == (100, 90)
    assert found["outcome"] == "below_minimum"
    assert hass.states.get("binary_sensor.b_override").state == "off"
    # After a break, a new move: 90 → 70 counts
    for state, pos in (("closing", 80), ("open", 70)):
        move(hass, state, pos)
    await wait_idle(hass, entry)
    await quiet(hass, entry, freezer, 6)
    found = last_move(hass)
    assert (found["from"]["position"], found["to"]["position"]) == (90, 70)
    assert found["outcome"] == "override_started"


@pytest.mark.real_move_quiet
async def test_a_lift_and_its_slat_correction_are_one_lift(
    hass: HomeAssistant, covers, setup, freezer
) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "open", 100, 100)  # (ours: within the open's travel time)
    await wait_idle(hass, entry)
    await quiet(hass, entry, freezer, 130)
    # Down 5 % (the slats close), then the slats opened again a bit
    for state, pos, tilt in (("closing", 98, 0), ("open", 95, 0)):
        move(hass, state, pos, tilt)
    await wait_idle(hass, entry)
    await quiet(hass, entry, freezer, 2)
    for state, pos, tilt in (("opening", 95, 30), ("open", 95, 60)):
        move(hass, state, pos, tilt)
    await wait_idle(hass, entry)
    await quiet(hass, entry, freezer, 6)
    found = last_move(hass)
    assert (found["to"]["position"], found["to"]["tilt"]) == (95, 60)
    assert found["outcome"] == "below_minimum"
    assert hass.states.get("binary_sensor.b_override").state == "off"
