"""Keep until raised by hand (the latch) and the cover's own state as a
blind condition, in Home Assistant."""

import pytest

from homeassistant.core import Context, HomeAssistant

from .conftest import FEATURES, add_cover, blind, blind_of, wait_idle
from .test_hand_moves import quiet
from .test_recipes import with_rows

USER = Context(user_id="abc")


def keep_down_row(**fields):
    """Someone home and the blind not fully open at night: hold; latched
    from dawn until raised by hand."""
    return {
        "id": "keep_down",
        "name": "Keep down",
        "blind_conditions": ["occupied", "cover_not_open"],
        "conditions": [
            {
                "condition": "numeric_state",
                "entity_id": "sun.sun",
                "attribute": "elevation",
                "below": -6,
            }
        ],
        "target": "hold",
        "keep_until_raised": True,
        **fields,
    }


def move(hass, pos, state="open", tilt=None, context=USER):
    attributes = {"supported_features": FEATURES, "current_position": pos}
    if tilt is not None:
        attributes["current_tilt_position"] = tilt
    hass.states.async_set("cover.b", state, attributes, context=context)


def sun(hass, elevation):
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": elevation})


def target(hass):
    return hass.states.get("sensor.b_target")


def trace(hass, row):
    """A row's line in the trace, without its label."""
    prefix = f"{row}: "
    return next(
        line[len(prefix) :]
        for line in target(hass).attributes["trace"]
        if line.startswith(prefix)
    )


async def night(hass, covers, setup, options=None, **row_fields):
    add_cover(hass, "cover.b")
    sun(hass, -10)
    hass.states.async_set("binary_sensor.shade", "off")
    hass.states.async_set("binary_sensor.someone_home", "on")
    entry = await setup(
        {
            "rules": with_rows(keep_down_row(**row_fields)),
            "occupancy_sensors": ["binary_sensor.someone_home"],
            "open_delay": 0,
            **(options or {}),
        },
        [blind("cover.b", sun_sensor="binary_sensor.shade")],
    )
    covers.clear()
    return entry


async def test_lowered_at_night_stays_until_raised(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await night(hass, covers, setup)
    # Lowered partly at night: the row applies, nothing is sent. The
    # target was hold, so the move starts no override
    move(hass, 40)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "active"
    assert hass.states.get("binary_sensor.b_override").state == "off"
    # Dawn: the row's condition ends, the latch holds it
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert target(hass).state == "hold"
    assert trace(hass, "10. Keep down") == ("leaving until raised by hand")
    # The sun comes: still held
    hass.states.async_set("binary_sensor.shade", "on")
    await wait_idle(hass, entry)
    assert covers.simple() == []
    # Lowered further and the slats tilted: the latch stays
    move(hass, 20)
    await wait_idle(hass, entry)
    last_move = hass.states.get("binary_sensor.b_override").attributes["last_move"]
    assert last_move["outcome"] == "during_hold"
    move(hass, 20, tilt=80)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "leaving until raised by hand"
    assert target(hass).state == "hold"
    assert target(hass).attributes["rule"] == "10. Keep down"
    assert hass.states.get("binary_sensor.b_override").state == "off"
    # Raised: the latch ends, no override, the rules decide at once
    move(hass, 60)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "off"
    last_move = hass.states.get("binary_sensor.b_override").attributes["last_move"]
    assert (last_move["outcome"], last_move["to"]["position"]) == ("hold_ended", 60)
    assert target(hass).state == "shade"
    assert covers.simple() == [("stop_cover", "cover.b")]


async def test_override_with_an_end_time_starts_during_a_hold(
    hass: HomeAssistant, covers, setup
) -> None:
    """An override that ends after some minutes keeps the blind still
    after the hold ends, so a hand move during a hold starts one."""
    entry = await night(
        hass, covers, setup, {"override_end": "minutes", "override_minutes": 30}
    )
    move(hass, 40)
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    move(hass, 40, tilt=80)
    await wait_idle(hass, entry)
    assert hass.states.get("binary_sensor.b_override").state == "on"
    assert target(hass).attributes["rule"] == "4. Manual override"


async def test_raised_without_sun_opens_even_if_open_was_sent_last(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await night(hass, covers, setup)
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    move(hass, 40)
    await wait_idle(hass, entry)
    # The last command before the night was "open"; it's sent again
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_fully_open_at_dawn_isnt_latched(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await night(hass, covers, setup)
    move(hass, 40)
    await wait_idle(hass, entry)
    move(hass, 100)  # raised again at night: fully open, no latch
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "inactive"
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "inactive"


async def test_latch_survives_a_restart_and_a_resend(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await night(hass, covers, setup)
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    assert target(hass).attributes["rule"] == "10. Keep down"
    blind_of(entry, "cover.b").resend()
    await wait_idle(hass, entry)
    assert target(hass).attributes["rule"] == "10. Keep down"
    assert covers.simple() == []


async def test_set_mode_ends_the_latch(hass: HomeAssistant, covers, setup) -> None:
    entry = await night(hass, covers, setup)
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    blind_of(entry, "cover.b").set_mode("auto")
    await wait_idle(hass, entry)
    assert target(hass).state == "open"
    assert covers.simple() == [("open_cover", "cover.b")]


async def test_keep_only_while_ends_the_latch(
    hass: HomeAssistant, covers, setup
) -> None:
    entry = await night(
        hass,
        covers,
        setup,
        keep_while=[
            {
                "condition": "state",
                "entity_id": "binary_sensor.someone_home",
                "state": "on",
            }
        ],
    )
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert target(hass).state == "hold"
    hass.states.async_set("binary_sensor.someone_home", "off")
    await wait_idle(hass, entry)
    assert target(hass).state == "open"


async def test_ignored_manual_moves_dont_end_the_latch(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    sun(hass, -10)
    hass.states.async_set("binary_sensor.someone_home", "on")
    entry = await setup(
        {
            "rules": with_rows(keep_down_row()),
            "occupancy_sensors": ["binary_sensor.someone_home"],
            "override_enabled": False,
        },
        [blind("cover.b")],
    )
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    move(hass, 60)
    await wait_idle(hass, entry)
    assert target(hass).attributes["rule"] == "10. Keep down"


async def test_cover_open_condition(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup(
        {
            "rules": [
                {
                    "id": "down",
                    "blind_conditions": ["cover_not_open"],
                    "target": "hold",
                },
                {"id": "up", "blind_conditions": ["cover_open"], "target": "hold"},
            ]
        },
        [blind("cover.b")],
    )
    assert target(hass).attributes["rule"] == "2. up"
    move(hass, 50)
    await wait_idle(hass, entry)
    assert target(hass).attributes["rule"] == "1. down"
    move(hass, 50, "opening")
    await wait_idle(hass, entry)
    assert target(hass).attributes["rule"] == "1. down"
    hass.states.async_set("cover.b", "unavailable")
    await wait_idle(hass, entry)
    assert blind_of(entry, "cover.b").conds[:2] == [None, None]


async def test_latch_ends_when_fully_open(hass: HomeAssistant, covers, setup) -> None:
    entry = await night(hass, covers, setup, {"override_enabled": False})
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert target(hass).state == "hold"
    # Manual moves are ignored, but fully open: the latch ends
    move(hass, 100)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "inactive"


@pytest.mark.real_move_quiet
async def test_raised_fully_open_ends_the_latch_without_an_override(
    hass: HomeAssistant, covers, setup, freezer
) -> None:
    """Raised all the way: fully open ends the latch at once, before the
    move is judged (5 s later). The move still ended the hold: no
    override, the rules decide."""
    entry = await night(hass, covers, setup)
    move(hass, 0, "closed")
    await quiet(hass, entry, freezer, 6)
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "leaving until raised by hand"
    for state, pos in (("opening", 40), ("opening", 80), ("open", 100)):
        move(hass, pos, state)
    await wait_idle(hass, entry)
    assert trace(hass, "10. Keep down") == "inactive"  # fully open: no latch
    await quiet(hass, entry, freezer, 6)
    override = hass.states.get("binary_sensor.b_override")
    assert override.state == "off"
    assert override.attributes["last_move"]["outcome"] == "hold_ended"
    assert target(hass).attributes["rule"] != "4. Manual override"


async def test_lowered_during_a_hold_opens_when_the_hold_ends(
    hass: HomeAssistant, covers, setup
) -> None:
    """The last command was "open", the blind was lowered during the hold:
    when the hold ends otherwise than by a hand move, "open" is sent again."""
    entry = await night(
        hass,
        covers,
        setup,
        keep_while=[
            {
                "condition": "state",
                "entity_id": "binary_sensor.someone_home",
                "state": "on",
            }
        ],
    )
    move(hass, 0, "closed")
    await wait_idle(hass, entry)
    sun(hass, -5)
    await wait_idle(hass, entry)
    assert target(hass).state == "hold"
    # Raised a little (too little to count): still held, nothing sent
    move(hass, 3)
    await wait_idle(hass, entry)
    assert covers.simple() == []
    # Kept only while someone is home: everyone leaves, the hold ends
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    covers.clear()
    hass.states.async_set("binary_sensor.someone_home", "off")
    await wait_idle(hass, entry)
    assert target(hass).state == "open"
    assert covers.simple() == [("open_cover", "cover.b")]
    # Sent: the next "open" isn't sent again
    covers.clear()
    blind_of(entry, "cover.b").refresh()
    await wait_idle(hass, entry)
    assert covers.simple() == []


@pytest.mark.parametrize(
    ("moved", "sent"), [(False, []), (True, [("open_cover", "cover.b")])]
)
async def test_a_hold_ends_with_a_command_only_after_a_move(
    hass: HomeAssistant, covers, setup, moved, sent
) -> None:
    """A plain hold (no latch): when it ends, the last command ("open") is
    sent again only if someone else moved the blind meanwhile."""
    entry = await night(
        hass,
        covers,
        setup,
        blind_conditions=["occupied"],
        keep_until_raised=False,
    )
    # "open" sent, then held
    hass.states.async_set("binary_sensor.someone_home", "off")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.b")]
    covers.clear()
    hass.states.async_set("binary_sensor.someone_home", "on")
    await wait_idle(hass, entry)
    assert target(hass).state == "hold"
    if moved:
        move(hass, 0, "closed")
        await wait_idle(hass, entry)
        assert covers.simple() == []
    hass.states.async_set("binary_sensor.someone_home", "off")
    await wait_idle(hass, entry)
    assert target(hass).state == "open"
    assert covers.simple() == sent
