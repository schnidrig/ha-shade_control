"""The send queue: pacing, catch-up, group coalescing, tilt sequences,
sun-following tilt and lift updates."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant

from .conftest import FEATURES_NO_TILT, add_cover, blind, blind_of, wait_idle


async def test_commands_paced_in_order(hass: HomeAssistant, covers, setup) -> None:
    for i in range(3):
        add_cover(hass, f"cover.b{i}", state="closed", current_position=0)
    entry = await setup({"command_gap": 0.05}, [blind(f"cover.b{i}") for i in range(3)])
    assert [c.entity_id for c in covers.calls] == ["cover.b0", "cover.b1", "cover.b2"]
    gaps = [b.at - a.at for a, b in zip(covers.calls, covers.calls[1:], strict=False)]
    assert all(g >= 0.049 for g in gaps), gaps
    # The pause holds for a command that comes later, too
    covers.clear()
    blind_of(entry, "cover.b0").set_mode("closed")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b0")]


async def test_each_call_exactly_once_with_zero_gap(
    hass: HomeAssistant, covers, setup
) -> None:
    for i in range(4):
        add_cover(hass, f"cover.b{i}")
    entry = await setup({}, [blind(f"cover.b{i}") for i in range(4)])
    covers.clear()
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"entity_id": "all", "mode": "closed"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert sorted(covers.simple()) == [("close_cover", f"cover.b{i}") for i in range(4)]


async def test_unavailable_cover_caught_up(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    covers.clear()
    hass.states.async_set("cover.b", "unavailable", {"supported_features": 15})
    await hass.async_block_till_done()
    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    assert covers.simple() == []
    assert "unavailable" in hass.states.get("sensor.b_target").attributes["reason"]
    add_cover(hass, "cover.b")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]


def group(hass, entity_id, members, state="open"):
    hass.states.async_set(
        entity_id, state, {"entity_id": members, "supported_features": 11}
    )


async def test_group_coalescing(hass: HomeAssistant, covers, setup) -> None:
    for name in ("a", "b", "c", "d"):
        add_cover(hass, f"cover.{name}")
    group(hass, "cover.ab", ["cover.a", "cover.b"])
    group(hass, "cover.abc", ["cover.a", "cover.b", "cover.c"])
    group(hass, "cover.ae", ["cover.a", "cover.e"])  # cover.e isn't a blind
    entry = await setup(
        {"group_covers": ["cover.ab", "cover.abc", "cover.ae"]},
        [blind(f"cover.{n}") for n in ("a", "b", "c", "d")],
    )
    covers.clear()
    covers.update_state = False
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"entity_id": "all", "mode": "closed"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    # The largest group first; d goes alone
    assert covers.simple() == [("close_cover", "cover.abc"), ("close_cover", "cover.d")]
    for name in ("a", "b", "c"):
        assert blind_of(entry, f"cover.{name}").last_command == ["closed"]

    # One member needs something else: individual calls (and the 2-group
    # works where it can)
    covers.clear()
    for n in ("a", "b"):
        blind_of(entry, f"cover.{n}").set_mode("open")
    blind_of(entry, "cover.c").set_mode("shade")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.ab"), ("stop_cover", "cover.c")]


async def test_group_not_used_when_member_holds_or_unavailable(
    hass: HomeAssistant, covers, setup
) -> None:
    for name in ("a", "b"):
        add_cover(hass, f"cover.{name}")
    group(hass, "cover.ab", ["cover.a", "cover.b"])
    entry = await setup(
        {"group_covers": ["cover.ab"]}, [blind("cover.a"), blind("cover.b")]
    )
    blind_of(entry, "cover.b").set_mode("manual")
    covers.clear()
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"entity_id": "select.a_mode", "mode": "closed"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.a")]

    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    group(hass, "cover.ab", ["cover.a", "cover.b"], state="unavailable")
    covers.clear()
    for n in ("a", "b"):
        blind_of(entry, f"cover.{n}").set_mode("open")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.a"), ("open_cover", "cover.b")]


async def test_positions_never_grouped(hass: HomeAssistant, covers, setup) -> None:
    for name in ("a", "b"):
        add_cover(hass, f"cover.{name}")
    group(hass, "cover.ab", ["cover.a", "cover.b"])
    entry = await setup(
        {
            "group_covers": ["cover.ab"],
            "shade_action": "position",
            "shade_position": 30,
        },
        [blind("cover.a"), blind("cover.b")],
    )
    covers.clear()
    for n in ("a", "b"):
        blind_of(entry, f"cover.{n}").set_mode("shade")
    await wait_idle(hass, entry)
    assert covers.simple() == [
        ("set_cover_position", "cover.a"),
        ("set_cover_position", "cover.b"),
    ]
    assert covers.calls[0].data == {"position": 30}


async def test_tilt_sequence(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup(
        {"shade_action": "tilt", "shade_position": 0, "shade_tilt": 40},
        [blind("cover.b")],
    )
    covers.clear()
    covers.update_state = False
    b = blind_of(entry, "cover.b")
    b.set_mode("shade")
    await hass.async_block_till_done()
    # Step 1 sent; the cover is still moving, so no tilt yet
    for _ in range(50):
        if covers.calls:
            break
        await hass.async_block_till_done()
    hass.states.async_set(
        "cover.b", "closing", {"supported_features": 255, "current_position": 50}
    )
    import asyncio

    await asyncio.sleep(0.05)
    assert covers.simple() == [("close_cover", "cover.b")]
    hass.states.async_set(
        "cover.b", "closed", {"supported_features": 255, "current_position": 0}
    )
    await wait_idle(hass, entry)
    assert covers.simple() == [
        ("close_cover", "cover.b"),
        ("set_cover_tilt_position", "cover.b"),
    ]
    assert covers.calls[1].data == {"tilt_position": 40}
    # Dedup compares the whole shade action: unchanged, nothing sent
    covers.clear()
    b.refresh()
    await wait_idle(hass, entry)
    assert covers.simple() == []


async def test_tilt_sequence_cancelled_by_new_target(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    entry = await setup(
        {"shade_action": "tilt", "shade_position": 20}, [blind("cover.b")]
    )
    covers.clear()
    covers.update_state = False
    b = blind_of(entry, "cover.b")
    b.set_mode("shade")
    for _ in range(50):
        await hass.async_block_till_done()
        if covers.calls:
            break
    hass.states.async_set(
        "cover.b", "closing", {"supported_features": 255, "current_position": 50}
    )
    await hass.async_block_till_done()
    b.set_mode("open")
    await wait_idle(hass, entry)
    assert covers.simple() == [
        ("set_cover_position", "cover.b"),
        ("open_cover", "cover.b"),
    ]


async def test_tilt_needs_tilt_support(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b", features=FEATURES_NO_TILT)
    entry = await setup(
        {"shade_action": "tilt", "shade_position": 0}, [blind("cover.b")]
    )
    covers.clear()
    blind_of(entry, "cover.b").set_mode("shade")
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]


async def test_block_the_sun(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("sensor.profile", "10")
    entry = await setup(
        {"shade_action": "tilt", "tilt_mode": "block_sun", "shade_position": 0},
        [blind("cover.b", profile_sensor="sensor.profile")],
    )
    covers.clear()
    blind_of(entry, "cover.b").set_mode("shade")
    await wait_idle(hass, entry)
    assert covers.simple() == [
        ("close_cover", "cover.b"),
        ("set_cover_tilt_position", "cover.b"),
    ]
    assert covers.calls[1].data == {"tilt_position": 27}
    attrs = hass.states.get("sensor.b_target").attributes
    assert attrs["tilt_target"] == 27 and attrs["profile_angle"] == 10
    # A small change, or too soon: nothing
    covers.clear()
    hass.states.async_set("sensor.profile", "12")
    await wait_idle(hass, entry)
    hass.states.async_set("sensor.profile", "30")
    await wait_idle(hass, entry)
    assert covers.simple() == []
    # After the interval: only the tilt, never the lift
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("set_cover_tilt_position", "cover.b")]
    # Profile angle unknown: keep the tilt
    covers.clear()
    hass.states.async_set("sensor.profile", "unavailable")
    freezer.tick(timedelta(minutes=20))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == []


async def test_follow_open_limit(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("sensor.limit", "60")
    hass.states.async_set("binary_sensor.shade", "on")
    entry = await setup(
        {"shade_action": "tilt", "lift_mode": "open_limit", "shade_tilt": 30},
        [
            blind(
                "cover.b",
                open_limit_sensor="sensor.limit",
                shade_sensor="binary_sensor.shade",
            )
        ],
    )
    assert covers.simple() == [
        ("set_cover_position", "cover.b"),
        ("set_cover_tilt_position", "cover.b"),
    ]
    assert covers.calls[0].data == {"position": 60}
    covers.clear()
    hass.states.async_set("sensor.limit", "40")  # lower, but not within 10 min
    await wait_idle(hass, entry)
    assert covers.simple() == []
    freezer.tick(timedelta(minutes=10, seconds=1))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [  # then lower, and re-tilt
        ("set_cover_position", "cover.b"),
        ("set_cover_tilt_position", "cover.b"),
    ]
    assert covers.calls[0].data == {"position": 40}
    covers.clear()
    hass.states.async_set("sensor.limit", "42")  # too small a change
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == []
    hass.states.async_set("sensor.limit", "70")  # raise at once: interval passed
    await wait_idle(hass, entry)
    assert covers.simple()[0] == ("set_cover_position", "cover.b")
    assert covers.calls[0].data == {"position": 70}
    covers.clear()
    hass.states.async_set("sensor.limit", "unknown")  # keep the position
    freezer.tick(timedelta(minutes=30))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == []
    hass.states.async_set("sensor.limit", "100")  # fully up, no tilt
    await wait_idle(hass, entry)
    assert covers.simple() == [("set_cover_position", "cover.b")]
    assert covers.calls[0].data == {"position": 100}


async def test_awning_actions(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.a", device_class="awning")
    entry = await setup(
        {"awning_action": "position", "awning_position": 70},
        [blind("cover.a", kind="awning")],
    )
    a = blind_of(entry, "cover.a")
    covers.clear()
    for mode in ("shade", "open", "shade", "closed"):
        a.set_mode(mode)
        await wait_idle(hass, entry)
    assert covers.simple() == [
        ("set_cover_position", "cover.a"),
        ("close_cover", "cover.a"),
        ("set_cover_position", "cover.a"),
        ("close_cover", "cover.a"),
    ]


async def test_master_switch(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    covers.clear()
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.shade_control_automation"},
        blocking=True,
    )
    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    assert covers.simple() == []
    assert (
        "Master switch off" in hass.states.get("sensor.b_target").attributes["reason"]
    )
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": "switch.shade_control_automation"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
    # Restored after a restart
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.shade_control_automation"},
        blocking=True,
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    assert hass.states.get("switch.shade_control_automation").state == "off"


async def test_forced_resends(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    covers.clear()
    for domain, service, data in (
        ("select", "select_option", {"entity_id": "select.b_mode", "option": "auto"}),
        ("shade_control", "resend", {"entity_id": "select.b_mode"}),
        ("button", "press", {"entity_id": "button.b_resend"}),
        ("button", "press", {"entity_id": "button.shade_control_resend_all"}),
    ):
        await hass.services.async_call(domain, service, data, blocking=True)
        await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")] * 4
