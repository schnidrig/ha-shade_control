"""A blind's lowest position (e.g. a cat flap under it), optionally only
while an entity is on."""

from custom_components.shade_control.testing import TestInputs, from_form
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import (
    FEATURES,
    add_cover,
    blind,
    blind_of,
    form_fields,
    nest,
    wait_idle,
)

SUN = "binary_sensor.sun"
FLAP = "input_boolean.cat_flap"


def calls(covers):
    return [(c.service, c.data) for c in covers.calls]


def move(hass, state, pos, context=None):
    hass.states.async_set(
        "cover.b",
        state,
        {"supported_features": FEATURES, "current_position": pos},
        context=context,
    )


async def test_closed_and_shade_stop_at_lowest(
    hass: HomeAssistant, covers, setup
) -> None:
    """closed, Close and a favourite position become the lowest position;
    a position above it is kept, one below it is raised."""
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup(
        {"open_delay": 0},
        [blind("cover.b", sun_sensor=SUN, lowest_position=30)],
    )
    b = blind_of(entry, "cover.b")
    covers.clear()
    b.set_mode("closed")
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]
    assert "lowest position, 30 %" in b.reason
    for settings, expected in (
        ({"shade_action": "favourite"}, 30),
        ({"shade_action": "close"}, 30),
        ({"shade_action": "position", "shade_position": 50}, 50),
        ({"shade_action": "position", "shade_position": 10}, 30),
    ):
        b.settings.update(settings)
        covers.clear()
        b.set_mode("shade")
        await wait_idle(hass, entry)
        assert calls(covers) == [("set_cover_position", {"position": expected})]
    # Opening isn't limited
    covers.clear()
    b.set_mode("open")
    await wait_idle(hass, entry)
    assert calls(covers) == [("open_cover", {})]


async def test_lift_and_tilt_and_open_limit(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "on")
    hass.states.async_set("sensor.limit", "10")
    entry = await setup(
        {"shade_action": "tilt", "shade_position": 0, "shade_tilt": 40},
        [blind("cover.b", sun_sensor=SUN, lowest_position=25)],
    )
    # Lift 0 would close: the lift stops at 25 and the tilt follows
    assert calls(covers) == [
        ("set_cover_position", {"position": 25}),
        ("set_cover_tilt_position", {"tilt_position": 40}),
    ]
    b = blind_of(entry, "cover.b")
    b.settings.update(lift_mode="open_limit", open_limit_sensor="sensor.limit")
    covers.clear()
    b.resend()
    await wait_idle(hass, entry)
    assert calls(covers)[0] == ("set_cover_position", {"position": 25})


async def test_only_while(hass: HomeAssistant, covers, setup) -> None:
    """The limit applies while the entity is on or unknown; a change re-sends."""
    add_cover(hass, "cover.b")
    hass.states.async_set(FLAP, "off")
    entry = await setup(
        {}, [blind("cover.b", lowest_position=30, lowest_position_while=FLAP)]
    )
    b = blind_of(entry, "cover.b")
    b.set_mode("closed")
    await wait_idle(hass, entry)
    covers.clear()
    hass.states.async_set(FLAP, "on")
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]
    covers.clear()
    hass.states.async_set(FLAP, "off")
    await wait_idle(hass, entry)
    assert calls(covers) == [("close_cover", {})]
    covers.clear()
    hass.states.async_set(FLAP, "unavailable")
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]


async def test_moves_below_are_sent_back(hass: HomeAssistant, covers, setup) -> None:
    """A remote, a user or an automation moving the blind below the limit:
    back up at once, in every mode; the override still starts."""
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "off")
    entry = await setup(
        {"open_delay": 0}, [blind("cover.b", sun_sensor=SUN, lowest_position=30)]
    )
    covers.clear()
    move(hass, "closing", 60)  # a remote press, still above
    await wait_idle(hass, entry)
    assert covers.calls == []
    move(hass, "closing", 20)  # now below
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]
    assert hass.states.get("binary_sensor.b_override").state == "on"
    # In manual mode too, and for a user's move
    b = blind_of(entry, "cover.b")
    b.set_mode("manual")
    await wait_idle(hass, entry)
    covers.clear()
    move(hass, "closed", 0, Context(user_id="abc"))
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]
    # Our own move to the limit doesn't trigger again (a cover that lands
    # one step lower during its travel)
    b.set_mode("open")
    await wait_idle(hass, entry)
    covers.clear()
    covers.update_state = False
    b.set_mode("closed")
    await wait_idle(hass, entry)
    move(hass, "closing", 60)
    move(hass, "closing", 29)
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]


async def test_limit_turning_on_raises_a_low_blind(
    hass: HomeAssistant, covers, setup
) -> None:
    """The entity turning on while the blind is below (here in manual
    mode, where nothing else is sent) sends it up to the limit."""
    add_cover(hass, "cover.b")
    hass.states.async_set(FLAP, "off")
    entry = await setup(
        {}, [blind("cover.b", lowest_position=30, lowest_position_while=FLAP)]
    )
    blind_of(entry, "cover.b").set_mode("manual")
    await wait_idle(hass, entry)
    move(hass, "closed", 0, Context(user_id="abc"))  # no limit yet
    await wait_idle(hass, entry)
    covers.clear()
    hass.states.async_set(FLAP, "on")
    await wait_idle(hass, entry)
    assert calls(covers) == [("set_cover_position", {"position": 30})]


async def test_cover_without_position_opens(hass: HomeAssistant, covers, setup) -> None:
    """Never close: a cover that can't take a position opens instead."""
    add_cover(hass, "cover.b", features=1 | 2)
    entry = await setup({}, [blind("cover.b", lowest_position=30)])
    covers.clear()
    blind_of(entry, "cover.b").set_mode("closed")
    await wait_idle(hass, entry)
    assert calls(covers) == [("open_cover", {})]


async def test_awnings_and_no_limit_unchanged(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.a", device_class="awning")
    add_cover(hass, "cover.b")
    entry = await setup(
        {},
        [
            blind("cover.a", kind="awning", lowest_position=30),
            blind("cover.b"),
        ],
    )
    covers.clear()
    for cover in ("cover.a", "cover.b"):
        blind_of(entry, cover).set_mode("closed")
    await wait_idle(hass, entry)
    assert covers.simple() == [
        ("close_cover", "cover.a"),
        ("close_cover", "cover.b"),
    ]
    assert blind_of(entry, "cover.b").last_command == ["closed"]


async def test_test_mode(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b", lowest_position=30)])
    b = blind_of(entry, "cover.b")
    on = b.simulate(TestInputs({"mode": "closed"}))
    assert on.command == "set_cover_position (position 30)"
    off = b.simulate(TestInputs({"mode": "closed", "lowest_position_while": False}))
    assert off.command == "close_cover"
    assert from_form({"inputs": {"lowest_position_while": "off"}}).values == {
        "lowest_position_while": False
    }
    assert b.live_inputs()["lowest_position_while"] is None  # no entity


async def test_flow(hass: HomeAssistant, covers, setup) -> None:
    """The fields are on the basics form; a cover without positions gets an
    error; an awning drops them."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.nopos", features=1 | 2)
    entry = await setup({}, [blind("cover.b"), blind("cover.nopos")])
    sub = next(s for s in entry.subentries.values() if s.data["cover"] == "cover.b")
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    assert {"lowest_position", "lowest_position_while"} <= set(form_fields(r))
    basics = {"cover": "cover.b", "kind": "blind", "ignore_season": False}
    r2 = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {**basics, "lowest_position": 30, "lowest_position_while": FLAP}),
    )
    r2 = await hass.config_entries.subentries.async_configure(
        r2["flow_id"],
        nest(r2, {"shade_choice": "default", "manual_override": "default"}),
    )
    if r2["type"] is FlowResultType.FORM:  # values step
        r2 = await hass.config_entries.subentries.async_configure(
            r2["flow_id"], nest(r2, {})
        )
    r2 = await hass.config_entries.subentries.async_configure(
        r2["flow_id"], {"next_step_id": "save"}
    )
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["lowest_position"] == 30
    assert data["lowest_position_while"] == FLAP

    other = next(
        s for s in entry.subentries.values() if s.data["cover"] == "cover.nopos"
    )
    r = await entry.start_subentry_reconfigure_flow(hass, other.subentry_id)
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {**basics, "cover": "cover.nopos", "lowest_position": 30}),
    )
    assert r["errors"] == {"base": "no_position"}
    # As an awning the limit is dropped, so no error
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(
            r,
            {**basics, "cover": "cover.nopos", "kind": "awning", "lowest_position": 30},
        ),
    )
    assert r["step_id"] == "shade"
