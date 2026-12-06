"""Setup, entities, entity ids, devices and areas."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .conftest import add_cover, blind, blind_of, wait_idle


async def test_entities_and_ids(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.living_room")
    hass.states.async_set("binary_sensor.shade_1", "off")
    entry = await setup(
        blinds=[blind("cover.living_room", sun_sensor="binary_sensor.shade_1")]
    )
    for entity_id in (
        "select.living_room_mode",
        "sensor.living_room_target",
        "binary_sensor.living_room_override",
        "button.living_room_resend",
        "button.living_room_override_reset",
        "switch.shade_control_automation",
        "binary_sensor.shade_control_shading_season",
        "binary_sensor.shade_control_wind_protection",
        "binary_sensor.shade_control_rain_protection",
        "button.shade_control_resend_all",
    ):
        assert hass.states.get(entity_id) is not None, entity_id
    assert hass.states.get("select.living_room_mode").state == "auto"
    assert hass.states.get("sensor.living_room_target").state == "open"
    assert hass.states.get("switch.shade_control_automation").state == "on"
    # Already open after a start: the start sends what's needed, once
    assert covers.simple() == [("open_cover", "cover.living_room")]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_no_area_prefix_and_area_copied(
    hass: HomeAssistant, covers, setup
) -> None:
    area = ar.async_get(hass).async_create("Living Room")
    ent = er.async_get(hass).async_get_or_create("cover", "demo", "living_room")
    er.async_get(hass).async_update_entity(ent.entity_id, area_id=area.id)
    add_cover(hass, ent.entity_id)
    entry = await setup(blinds=[blind(ent.entity_id, title="Living Room")])
    b = blind_of(entry, ent.entity_id)
    device = dr.async_get(hass).async_get_device_by_identifier(
        ("shade_control", b.id), entry.entry_id
    )
    assert device.area_id == area.id
    object_id = ent.entity_id.split(".")[1]
    assert hass.states.get(f"select.{object_id}_mode") is not None
    assert (
        er.async_get(hass).async_get(f"select.{object_id}_mode").device_id == device.id
    )


async def test_restart_with_unchanged_target_sends_nothing(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.z1")
    hass.states.async_set("binary_sensor.s", "on")
    entry = await setup(blinds=[blind("cover.z1", sun_sensor="binary_sensor.s")])
    assert covers.simple() == [("stop_cover", "cover.z1")]
    blind_of(entry, "cover.z1").set_mode("closed")
    await wait_idle(hass, entry)
    covers.clear()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait_idle(hass, entry)
    assert covers.simple() == []
    assert hass.states.get("select.z1_mode").state == "closed"
    # The target changed while it was down: sent after the restart
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    covers.clear()
    hass.states.async_set("binary_sensor.s", "off")
    await hass.config_entries.async_setup(entry.entry_id)
    await wait_idle(hass, entry)
    assert covers.simple() == []  # still closed by mode
    blind_of(entry, "cover.z1").set_mode("auto")
    await wait_idle(hass, entry)
    assert covers.simple() == [("open_cover", "cover.z1")]


async def test_waits_for_home_assistant_to_start(
    hass: HomeAssistant, covers, setup
) -> None:
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import CoreState

    hass.set_state(CoreState.starting)
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b", sun_sensor="binary_sensor.late")])
    assert covers.simple() == []  # nothing decided yet
    hass.states.async_set("binary_sensor.late", "on")  # appears during startup
    await hass.async_block_till_done()
    assert covers.simple() == []
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await wait_idle(hass, entry)
    assert covers.simple() == [("stop_cover", "cover.b")]
