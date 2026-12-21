"""Group covers: all blinds, all awnings, floors (or areas), facades
(groups.py, docs/internals.md)."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shade_control.const import DOMAIN
from custom_components.shade_control.groups import facade
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Context, CoreState, HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
)

from .conftest import add_cover, blind, blind_of, wait_idle


def window(
    hass: HomeAssistant, name: str, orientation: float, ready: bool = True
) -> str:
    """A window as sun_exposure has it: a device with a sun sensor and an
    entity with the orientation. Returns the sun sensor. Not ready: only in
    the registry, without states."""
    entry = MockConfigEntry(domain="sun_exposure", title=name)
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("sun_exposure", name)}
    )
    entities = er.async_get(hass)
    sun = entities.async_get_or_create(
        "binary_sensor",
        "sun_exposure",
        f"{name}_sun",
        device_id=device.id,
        suggested_object_id=f"{name}_sunshine",
    ).entity_id
    clear = entities.async_get_or_create(
        "binary_sensor",
        "sun_exposure",
        f"{name}_clear",
        device_id=device.id,
        suggested_object_id=f"{name}_clear_sky_sun",
    ).entity_id
    if ready:
        hass.states.async_set(sun, "off")
        hass.states.async_set(clear, "off", {"orientation": orientation})
    return sun


def device_of(hass: HomeAssistant, entry, cover: str) -> dr.DeviceEntry:
    """A blind's device."""
    blind_id = blind_of(entry, cover).id
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, blind_id), entry.entry_id
    )
    assert device is not None
    return device


def test_facade() -> None:
    """Within 45° of north, east, south, west."""
    assert [facade(a) for a in (0, 44, 46, 134, 180, 224, 226, 314, 316, -10)] == [
        "north",
        "north",
        "east",
        "east",
        "south",
        "south",
        "west",
        "west",
        "north",
        "north",
    ]


async def test_groups(hass: HomeAssistant, covers, setup) -> None:
    """All blinds, all awnings, each floor, each facade with blinds; a
    group's state is its blinds' together; it follows blinds moving and is
    removed once empty."""
    for cover in ("cover.a", "cover.b"):
        add_cover(hass, cover)
    add_cover(hass, "cover.c", device_class="awning")
    east = window(hass, "kitchen", 92.5)
    entry = await setup(
        {},
        [
            blind("cover.a", sun_sensor=east),
            blind("cover.b"),
            blind("cover.c", kind="awning"),
        ],
    )
    ground = fr.async_get(hass).async_create("Ground floor")
    upstairs = fr.async_get(hass).async_create("Upstairs")
    kitchen = ar.async_get(hass).async_create("Kitchen", floor_id=ground.floor_id)
    bedroom = ar.async_get(hass).async_create("Bedroom", floor_id=upstairs.floor_id)
    devices = dr.async_get(hass)
    devices.async_update_device(
        device_of(hass, entry, "cover.a").id, area_id=kitchen.id
    )
    devices.async_update_device(
        device_of(hass, entry, "cover.b").id, area_id=kitchen.id
    )
    await hass.async_block_till_done()

    floor = f"cover.shade_control_floor_{ground.floor_id}"
    state = hass.states.get("cover.shade_control_all_blinds")
    assert state.attributes["entity_id"] == ["cover.a_wrapper", "cover.b_wrapper"]
    assert state.attributes["friendly_name"] == "Shade control All blinds"
    awnings = hass.states.get("cover.shade_control_all_awnings")
    assert awnings.attributes["entity_id"] == ["cover.c_wrapper"]
    assert hass.states.get(floor).attributes["entity_id"] == [
        "cover.a_wrapper",
        "cover.b_wrapper",
    ]
    assert hass.states.get(floor).name == "Shade control Ground floor"
    facing = hass.states.get("cover.shade_control_facade_east")
    assert facing.attributes["entity_id"] == ["cover.a_wrapper"]
    assert hass.states.get("cover.shade_control_facade_west") is None

    # Together: open while any is, the mean position
    hass.states.async_set(
        "cover.a",
        "closed",
        {**hass.states.get("cover.a").attributes, "current_position": 0},
    )
    await hass.async_block_till_done()
    state = hass.states.get(floor)
    assert state.state == "open" and state.attributes["current_position"] == 50

    # A blind moves upstairs: both floors follow
    devices.async_update_device(
        device_of(hass, entry, "cover.b").id, area_id=bedroom.id
    )
    await hass.async_block_till_done()
    assert hass.states.get(floor).attributes["entity_id"] == ["cover.a_wrapper"]
    assert hass.states.get(floor).state == "closed"
    upper = f"cover.shade_control_floor_{upstairs.floor_id}"
    assert hass.states.get(upper).attributes["entity_id"] == ["cover.b_wrapper"]
    # And the last one leaves the ground floor: its group goes
    devices.async_update_device(
        device_of(hass, entry, "cover.a").id, area_id=bedroom.id
    )
    await hass.async_block_till_done()
    assert hass.states.get(floor) is None
    assert er.async_get(hass).async_get(floor) is None


async def test_facade_of_a_window_that_starts_later(
    hass: HomeAssistant, covers, setup
) -> None:
    """The window's entities get their states after shade_control's setup: the
    facade follows. It stays while they are unavailable, and changes with
    the orientation."""
    add_cover(hass, "cover.a")
    sun = window(hass, "kitchen", 92.5, ready=False)
    entry = await setup({}, [blind("cover.a", sun_sensor=sun)])
    east = "cover.shade_control_facade_east"
    clear = "binary_sensor.kitchen_clear_sky_sun"
    assert hass.states.get(east) is None

    hass.states.async_set(clear, "off", {"orientation": 92.5})
    await hass.async_block_till_done()
    assert hass.states.get(east).attributes["entity_id"] == ["cover.a_wrapper"]

    # Unavailable (its integration reloads), and a registry change meanwhile
    hass.states.async_set(clear, "unavailable")
    area = ar.async_get(hass).async_create("Kitchen")
    dr.async_get(hass).async_update_device(
        device_of(hass, entry, "cover.a").id, area_id=area.id
    )
    await hass.async_block_till_done()
    assert hass.states.get(east).state == "open"

    hass.states.async_set(clear, "off", {"orientation": 200})
    await hass.async_block_till_done()
    assert hass.states.get(east) is None
    assert hass.states.get("cover.shade_control_facade_south").state == "open"


async def test_facade_of_a_window_registered_during_start(
    hass: HomeAssistant, covers, setup
) -> None:
    """The window isn't even registered at shade_control's setup: its facade
    comes once Home Assistant has started."""
    hass.set_state(CoreState.starting)
    add_cover(hass, "cover.a")
    await setup({}, [blind("cover.a", sun_sensor="binary_sensor.kitchen_sunshine")])
    window(hass, "kitchen", 92.5)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert hass.states.get("cover.shade_control_facade_east").state == "open"


async def test_areas_without_floors(hass: HomeAssistant, covers, setup) -> None:
    """No blind's area has a floor: a group per area."""
    add_cover(hass, "cover.a")
    entry = await setup({}, [blind("cover.a")])
    kitchen = ar.async_get(hass).async_create("Kitchen")
    dr.async_get(hass).async_update_device(
        device_of(hass, entry, "cover.a").id, area_id=kitchen.id
    )
    await hass.async_block_till_done()
    state = hass.states.get(f"cover.shade_control_area_{kitchen.id}")
    assert state.attributes["entity_id"] == ["cover.a_wrapper"]


async def test_commands_go_to_the_paced_covers(
    hass: HomeAssistant, covers, setup
) -> None:
    """A group's command reaches each blind through its paced cover, as the
    caller: a move by hand."""
    add_cover(hass, "cover.a")
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.a"), blind("cover.b")])
    covers.clear()
    await hass.services.async_call(
        "cover",
        "close_cover",
        {"entity_id": "cover.shade_control_all_blinds"},
        blocking=True,
        context=Context(user_id="someone"),
    )
    await wait_idle(hass, entry)
    assert sorted(covers.simple()) == [
        ("close_cover", "cover.a"),
        ("close_cover", "cover.b"),
    ]
    assert hass.states.get("binary_sensor.a_override").state == "on"
    assert hass.states.get("binary_sensor.a_override").attributes["cause"] == "user"
    covers.clear()
    await hass.services.async_call(
        "cover",
        "set_cover_position",
        {"entity_id": "cover.shade_control_all_blinds", "position": 40},
        blocking=True,
        context=Context(user_id="someone"),
    )
    await wait_idle(hass, entry)
    assert sorted(
        (c.service, c.entity_id, c.data["position"]) for c in covers.calls
    ) == [
        ("set_cover_position", "cover.a", 40),
        ("set_cover_position", "cover.b", 40),
    ]
