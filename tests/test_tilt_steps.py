"""Slats that turn in whole motor steps: tilts on a step, re-tilt only
when the step changes, re-homing while the blind is fully down."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import (
    FEATURES_NO_TILT,
    add_cover,
    blind,
    blind_of,
    form_fields,
    nest,
    wait_idle,
)

BLOCK_SUN = {"shade_action": "tilt", "tilt_mode": "block_sun", "shade_position": 0}


def tilts(covers) -> list[int]:
    return [
        c.data["tilt_position"]
        for c in covers.calls
        if c.service == "set_cover_tilt_position"
    ]


async def _later(hass: HomeAssistant, entry, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)


async def test_block_the_sun_in_steps(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("sensor.profile", "10")
    entry = await setup(
        BLOCK_SUN,
        [blind("cover.b", profile_sensor="sensor.profile", tilt_steps=13)],
    )
    covers.clear()
    blind_of(entry, "cover.b").set_mode("shade")
    await wait_idle(hass, entry)
    # 25.3 % unstepped: the next step more closed is 10 of 13 (23 %), not
    # the 5 % multiple 25
    assert tilts(covers) == [23]
    attrs = hass.states.get("sensor.b_target").attributes
    assert attrs["tilt_steps_closed"] == 10 and attrs["tilt_steps"] == 13
    # 28.2 % is still step 10: nothing, even after the interval
    covers.clear()
    hass.states.async_set("sensor.profile", "12")
    await _later(hass, entry, freezer)
    assert covers.simple() == []
    # 31.2 %: step 9
    hass.states.async_set("sensor.profile", "14")
    await _later(hass, entry, freezer)
    assert tilts(covers) == [31]


async def test_fixed_tilt_on_nearest_step(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup(
        {"shade_action": "tilt", "shade_tilt": 50, "shade_position": 0},
        [blind("cover.b", tilt_steps=13)],
    )
    covers.clear()
    blind_of(entry, "cover.b").set_mode("shade")
    await wait_idle(hass, entry)
    assert tilts(covers) == [46]  # 6.5 steps closed: 7 (round half up)


async def test_without_steps_unchanged(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup(
        {"shade_action": "tilt", "shade_tilt": 50, "shade_position": 0},
        [blind("cover.b")],
    )
    covers.clear()
    blind_of(entry, "cover.b").set_mode("shade")
    await wait_idle(hass, entry)
    assert tilts(covers) == [50]


async def test_rehome_while_fully_down(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("sensor.profile", "10")
    entry = await setup(
        BLOCK_SUN,
        [
            blind(
                "cover.b",
                profile_sensor="sensor.profile",
                tilt_steps=13,
                tilt_rehome=2,
            )
        ],
    )
    b = blind_of(entry, "cover.b")
    b.set_mode("shade")
    await wait_idle(hass, entry)
    assert b.step_tilts == 1  # the lift reset it, the tilt counts
    covers.clear()
    hass.states.async_set("sensor.profile", "14")
    await _later(hass, entry, freezer)
    assert tilts(covers) == [31] and b.step_tilts == 2
    # Due: closed first (the motor stops at the end), then the steps
    covers.clear()
    hass.states.async_set("sensor.profile", "20")
    await _later(hass, entry, freezer)
    assert tilts(covers) == [0, 38]
    assert b.step_tilts == 1
    assert hass.states.get("cover.b").attributes["current_tilt_position"] == 38
    # Closing further after that: a plain re-tilt again
    covers.clear()
    hass.states.async_set("sensor.profile", "14")
    await _later(hass, entry, freezer)
    assert tilts(covers) == [31]


async def test_no_rehome_part_way_down(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Only at the lower end does the motor stop by itself."""
    add_cover(hass, "cover.b")
    hass.states.async_set("sensor.profile", "10")
    entry = await setup(
        {**BLOCK_SUN, "shade_position": 30},
        [
            blind(
                "cover.b", profile_sensor="sensor.profile", tilt_steps=13, tilt_rehome=1
            )
        ],
    )
    b = blind_of(entry, "cover.b")
    b.set_mode("shade")
    await wait_idle(hass, entry)
    covers.clear()
    hass.states.async_set("sensor.profile", "20")
    await _later(hass, entry, freezer)
    assert tilts(covers) == [38]
    assert b.step_tilts == 2


async def test_rehome_never(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    add_cover(hass, "cover.b")
    hass.states.async_set("sensor.profile", "10")
    entry = await setup(
        BLOCK_SUN,
        [
            blind(
                "cover.b", profile_sensor="sensor.profile", tilt_steps=13, tilt_rehome=0
            )
        ],
    )
    blind_of(entry, "cover.b").set_mode("shade")
    await wait_idle(hass, entry)
    covers.clear()
    for profile in ("14", "20", "25"):
        hass.states.async_set("sensor.profile", profile)
        await _later(hass, entry, freezer)
    assert tilts(covers) == [31, 38, 46]


async def test_flow(hass: HomeAssistant, covers, setup) -> None:
    """The fields are on the basics form, stored as whole numbers; a cover
    without tilt gets an error; an awning drops them."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.notilt", features=FEATURES_NO_TILT)
    entry = await setup({}, [blind("cover.b"), blind("cover.notilt")])
    sub = next(s for s in entry.subentries.values() if s.data["cover"] == "cover.b")
    r = await entry.start_subentry_reconfigure_flow(hass, sub.subentry_id)
    assert {"tilt_steps", "tilt_rehome"} <= set(form_fields(r))
    basics = {"cover": "cover.b", "kind": "blind", "ignore_season": False}
    r2 = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {**basics, "tilt_steps": 13.0})
    )
    r2 = await hass.config_entries.subentries.async_configure(
        r2["flow_id"],
        nest(r2, {"shade_choice": "default", "manual_override": "default"}),
    )
    if r2["type"] is FlowResultType.FORM:  # values step
        r2 = await hass.config_entries.subentries.async_configure(
            r2["flow_id"], nest(r2, {})
        )
    await hass.config_entries.subentries.async_configure(
        r2["flow_id"], {"next_step_id": "save"}
    )
    await hass.async_block_till_done()
    data = entry.subentries[sub.subentry_id].data
    assert data["tilt_steps"] == 13 and isinstance(data["tilt_steps"], int)
    assert "tilt_rehome" not in data

    other = next(
        s for s in entry.subentries.values() if s.data["cover"] == "cover.notilt"
    )
    r = await entry.start_subentry_reconfigure_flow(hass, other.subentry_id)
    nb = {**basics, "cover": "cover.notilt"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {**nb, "tilt_steps": 13})
    )
    assert r["errors"] == {"base": "no_tilt"}
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {**nb, "kind": "awning", "tilt_steps": 13})
    )
    assert r["step_id"] == "shade"
