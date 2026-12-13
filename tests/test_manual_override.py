"""Manual override detection in Home Assistant."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant

from .conftest import FEATURES, add_cover, blind, blind_of, wait_idle


def move(hass, state, pos, context=None):
    hass.states.async_set(
        "cover.b",
        state,
        {"supported_features": FEATURES, "current_position": pos},
        context=context,
    )


async def started(hass, covers, setup, **options):
    add_cover(hass, "cover.b")
    hass.states.async_set("binary_sensor.shade", "off")
    entry = await setup(
        {"open_delay": 0, **options},
        [blind("cover.b", sun_sensor="binary_sensor.shade")],
    )
    covers.clear()
    return entry


async def test_user_move_starts_override_until_target_changes(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    state = hass.states.get("binary_sensor.b_override")
    assert state.state == "on"
    assert state.attributes["cause"] == "user"
    assert state.attributes["until"] == "target_change"
    assert hass.states.get("sensor.b_target").state == "hold"
    # The sun comes: the target changes, the override ends, shade is sent
    hass.states.async_set("binary_sensor.shade", "on")
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert covers.simple() == [("stop_cover", "cover.b")]


async def test_small_moves_dont_start_override(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await started(hass, covers, setup, override_min_move=20)
    move(hass, "open", 100)
    await wait_idle(hass, entry)
    move(hass, "open", 90, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    # The next nudge takes it 20 % from where it was left
    move(hass, "open", 80, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"


async def test_remote_close_and_stop_a_tad(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "open", 100)
    await wait_idle(hass, entry)
    # A remote press: close, then stop 5 % lower, all without a context
    for state, pos in (("closing", 100), ("closing", 97), ("open", 95)):
        move(hass, state, pos)
        await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    for state, pos in (("closing", 92), ("open", 84)):
        move(hass, state, pos)
        await wait_idle(hass, entry)
    state = hass.states.get("binary_sensor.b_override")
    assert state.state == "on" and state.attributes["cause"] == "remote"


async def test_remote_and_automation_causes(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "closing", 50)  # no user, no parent: a remote press
    move(hass, "open", 50)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").attributes["cause"] == "remote"
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.b_override_reset"}, blocking=True
    )
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert covers.simple() == [("open_cover", "cover.b")]
    covers.clear()
    move(hass, "closed", 0, Context(parent_id="automation"))
    await wait_idle(hass, entry)
    assert (
        hass.states.get("binary_sensor.b_override").attributes["cause"] == "automation"
    )


async def test_own_changes_during_travel_dont_count(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await started(hass, covers, setup)
    covers.update_state = False
    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    # A controller that updates on its own timer, heading to the target
    move(hass, "closing", 70)
    move(hass, "closing", 30)
    move(hass, "closed", 0)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    # Unavailable and back doesn't count either
    move(hass, "unavailable", None)
    move(hass, "open", 100)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"


async def test_wind_still_acts_and_set_mode_ends(
    hass: HomeAssistant, covers, setup
) -> None:
    hass.states.async_set("binary_sensor.wind", "off")
    entry = await started(
        hass, covers, setup, wind_sensors=["binary_sensor.wind"], wind_hold=0
    )
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    hass.states.async_set("binary_sensor.wind", "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]
    # Wind changes the target: an override "until the target changes" ends
    assert hass.states.get("binary_sensor.b_override").state == "off"
    hass.states.async_set("binary_sensor.wind", "off")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b"), ("open_cover", "cover.b")]


async def test_set_mode_ends_override(hass: HomeAssistant, covers, setup) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert hass.states.get("sensor.b_target").state == "hold"
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"entity_id": "select.b_mode", "mode": "auto"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_ends_after_minutes_and_restored(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    entry = await started(
        hass, covers, setup, override_end="minutes", override_minutes=30
    )
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"
    assert covers.simple() == []
    freezer.tick(timedelta(minutes=30, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert covers.simple() == [("open_cover", "cover.b")]  # re-sent


async def test_user_move_right_after_favourite_counts(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await started(hass, covers, setup)
    blind_of(entry, "cover.b").set_mode("shade")  # favourite: no known end state
    await wait_idle(hass, entry)
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"


async def test_override_off_per_blind(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b", override_enabled=False)])
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"


async def test_set_mode_without_sending_takes_the_blind_as_it_is(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"entity_id": "select.b_mode", "mode": "closed", "send": False},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.simple() == []
    assert hass.states.get("binary_sensor.b_override").state == "off"
    assert hass.states.get("select.b_mode").state == "closed"
    target = hass.states.get("sensor.b_target")
    assert target.state == "closed"
    assert "without sending" in target.attributes["reason"]
    assert target.attributes["last_command"] == ["closed"]
    # The same target again isn't sent
    blind_of(entry, "cover.b").refresh()
    await wait_idle(hass, entry)
    assert covers.simple() == []
    # Setting a mode as usual still re-sends
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"entity_id": "select.b_mode", "mode": "closed"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_set_mode_without_sending_then_target_changes(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await started(hass, covers, setup)
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    blind_of(entry, "cover.b").set_mode("auto", send=False)
    await wait_idle(hass, entry)
    # Target open counts as sent, though the blind is closed
    assert covers.simple() == []
    assert hass.states.get("sensor.b_target").state == "open"
    # A later change of the target is sent as usual
    hass.states.async_set("binary_sensor.shade", "on")
    await wait_idle(hass, entry)
    assert covers.simple() == [("stop_cover", "cover.b")]


async def test_set_mode_without_sending_drops_a_waiting_command(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.a")
    add_cover(hass, "cover.b")
    entry = await setup({"command_gap": 0.2}, [blind("cover.a"), blind("cover.b")])
    await wait_idle(hass, entry)
    covers.clear()
    blind_of(entry, "cover.a").set_mode("closed")
    blind_of(entry, "cover.b").set_mode("closed")
    # cover.b's close still waits behind cover.a's
    blind_of(entry, "cover.b").set_mode("closed", send=False)
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.a")]
