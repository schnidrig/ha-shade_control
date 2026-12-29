"""Paced covers: state, pacing, stop, override, limits, hiding the
original and showing it again, following renames, form checks."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shade_control.const import DOMAIN
from custom_components.shade_control.override import CoverSnapshot
from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
    async_should_expose,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)
from homeassistant.setup import async_setup_component

from .conftest import FEATURES, add_cover, blind, blind_of, nest, wait_idle


def registered_cover(
    hass: HomeAssistant, object_id: str, area_id: str | None = None
) -> str:
    """A cover with a registry entry (it can be hidden), and its state."""
    reg = er.async_get(hass)
    entry = reg.async_get_or_create(
        "cover", "demo", object_id, suggested_object_id=object_id
    )
    if area_id:
        reg.async_update_entity(entry.entity_id, area_id=area_id)
    add_cover(hass, entry.entity_id)
    return entry.entity_id


async def close(hass: HomeAssistant, target: dict, context: Context | None = None):
    await hass.services.async_call(
        "cover", "close_cover", target, blocking=True, context=context
    )


def _snap(state: str) -> CoverSnapshot:
    return CoverSnapshot(state)


def subentry_of(entry: MockConfigEntry):
    return next(iter(entry.subentries.values()))


async def reload_with(hass: HomeAssistant, entry: MockConfigEntry, **data) -> None:
    """Change the (only) blind's settings; the entry reloads."""
    sub = subentry_of(entry)
    hass.config_entries.async_update_subentry(entry, sub, data={**sub.data, **data})
    await hass.async_block_till_done()
    await wait_idle(hass, entry)


async def test_mirrors_the_original(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b", current_tilt_position=30)
    await setup({}, [blind("cover.b", title="Bedroom")])
    state = hass.states.get("cover.b_wrapper")
    assert state.state == "open"
    assert state.attributes["current_position"] == 100
    assert state.attributes["current_tilt_position"] == 30
    assert state.attributes["supported_features"] == FEATURES
    assert state.attributes["device_class"] == "blind"
    assert state.attributes["original"] == "cover.b"
    assert state.attributes["friendly_name"] == "Bedroom"  # the blind's name
    hass.states.async_set(
        "cover.b", "closing", {"supported_features": FEATURES, "current_position": 40}
    )
    await hass.async_block_till_done()
    state = hass.states.get("cover.b_wrapper")
    assert state.state == "closing"
    assert state.attributes["current_position"] == 40
    hass.states.async_set("cover.b", "unavailable", {})
    await hass.async_block_till_done()
    assert hass.states.get("cover.b_wrapper").state == "unavailable"


async def test_group_commands_paced(hass: HomeAssistant, covers, setup) -> None:
    """A cover group calls each member: through the queue, a gap apart."""
    for i in range(3):
        add_cover(hass, f"cover.b{i}")
    entry = await setup({"command_gap": 0.05}, [blind(f"cover.b{i}") for i in range(3)])
    covers.clear()
    await close(hass, {"entity_id": [f"cover.b{i}_wrapper" for i in range(3)]})
    await wait_idle(hass, entry)
    assert sorted(covers.simple()) == [("close_cover", f"cover.b{i}") for i in range(3)]
    gaps = [b.at - a.at for a, b in zip(covers.calls, covers.calls[1:], strict=False)]
    assert all(g >= 0.049 for g in gaps), gaps


async def test_floor_target(hass: HomeAssistant, covers, setup) -> None:
    """Hidden originals: a floor reaches only the paced covers. Shown: both
    (the caveat in the docs)."""
    floor = fr.async_get(hass).async_create("Upstairs")
    area = ar.async_get(hass).async_create("Bedroom", floor_id=floor.floor_id)
    cover = registered_cover(hass, "bedroom", area.id)
    entry = await setup({}, [blind(cover, hide_original=True)])
    add_cover(hass, f"{cover}_raw")  # the original's state, under its new ID
    await hass.async_block_till_done()
    covers.clear()
    await close(hass, {"floor_id": floor.floor_id})
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", f"{cover}_raw")]

    await reload_with(hass, entry, hide_original=False)
    add_cover(hass, cover)
    await hass.async_block_till_done()
    covers.clear()
    await close(hass, {"floor_id": floor.floor_id})
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", cover), ("close_cover", cover)]


async def test_stop_past_the_queue(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.a")
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.a"), blind("cover.b")])
    queue = entry.runtime_data.queue
    queue.controller.options["command_gap"] = 30
    queue._last_sent = float("-inf")  # the first command goes at once
    covers.clear()
    await close(hass, {"entity_id": ["cover.a_wrapper", "cover.b_wrapper"]})
    await hass.async_block_till_done()
    # cover.b's close waits for the gap; stop goes out at once and drops it
    assert covers.simple() == [("close_cover", "cover.a")]
    await hass.services.async_call(
        "cover", "stop_cover", {"entity_id": "cover.b_wrapper"}, blocking=True
    )
    await hass.async_block_till_done()
    assert covers.simple() == [("close_cover", "cover.a"), ("stop_cover", "cover.b")]
    assert not queue.pending


async def test_new_command_replaces_a_waiting_one(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.a", state="closed", current_position=0)
    add_cover(hass, "cover.b")
    entry = await setup({"command_gap": 0.05}, [blind("cover.a"), blind("cover.b")])
    covers.clear()
    await close(hass, {"entity_id": ["cover.a_wrapper", "cover.b_wrapper"]})
    await hass.services.async_call(
        "cover",
        "set_cover_position",
        {"entity_id": "cover.b_wrapper", "position": 60},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert covers.simple() == [
        ("close_cover", "cover.a"),
        ("set_cover_position", "cover.b"),
    ]
    assert covers.calls[1].data == {"position": 60}


async def test_starts_an_override(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    b = blind_of(entry, "cover.b")
    covers.clear()
    await close(hass, {"entity_id": "cover.b_wrapper"}, Context(user_id="someone"))
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
    assert b.override.active and b.override.cause == "user"
    # The cover's change (it closed) is ours: not taken for a remote press
    assert b.override.is_own(
        hass.states.get("cover.b").context.id,
        None,
        b.override.commands[-1].at,
        *[_snap(s) for s in ("open", "closed")],
    )
    assert hass.states.get("binary_sensor.b_override").state == "on"

    # From an automation
    b.set_mode("auto")
    await wait_idle(hass, entry)
    assert not b.override.active
    await close(hass, {"entity_id": "cover.b_wrapper"}, Context(parent_id="run"))
    await wait_idle(hass, entry)
    assert b.override.cause == "automation"


async def test_close_and_stop_a_tad_starts_no_override(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    b = blind_of(entry, "cover.b")
    covers.update_state = False
    covers.clear()

    def report(state: str, pos: int, context: Context | None = None) -> None:
        attrs = {"supported_features": FEATURES, "current_position": pos}
        hass.states.async_set("cover.b", state, attrs, context=context)

    user = Context(user_id="someone")
    await close(hass, {"entity_id": "cover.b_wrapper"}, user)
    await wait_idle(hass, entry)
    report("closing", 100, Context(id=covers.calls[-1].context_id))
    report("closing", 97)  # the cover updating itself
    await hass.services.async_call(
        "cover", "stop_cover", {"entity_id": "cover.b_wrapper"}, blocking=True
    )
    await wait_idle(hass, entry)
    report("open", 95, Context(id=covers.calls[-1].context_id))
    await wait_idle(hass, entry)
    assert not b.override.active
    # Further down: the move from where it was left reaches the minimum
    await close(hass, {"entity_id": "cover.b_wrapper"}, user)
    await wait_idle(hass, entry)
    report("closing", 85, Context(id=covers.calls[-1].context_id))
    report("open", 85)
    await wait_idle(hass, entry)
    assert b.override.active and b.override.cause == "user"


async def test_manual_mode_sends_without_override(
    hass: HomeAssistant, covers, setup
) -> None:
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    b = blind_of(entry, "cover.b")
    b.set_mode("manual")
    await wait_idle(hass, entry)
    covers.clear()
    await close(hass, {"entity_id": "cover.b_wrapper"}, Context(user_id="someone"))
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.b")]
    assert not b.override.active
    assert b.mode == "manual"


async def test_position_limits_apply(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.b", state="closed", current_position=30)
    entry = await setup({}, [blind("cover.b", lowest_position=20, highest_position=80)])
    covers.clear()
    await close(hass, {"entity_id": "cover.b_wrapper"})
    await wait_idle(hass, entry)
    await hass.services.async_call(
        "cover", "open_cover", {"entity_id": "cover.b_wrapper"}, blocking=True
    )
    await wait_idle(hass, entry)
    assert [(c.service, c.data) for c in covers.calls] == [
        ("set_cover_position", {"position": 20}),
        ("set_cover_position", {"position": 80}),
    ]


async def test_hide_and_show_again(hass: HomeAssistant, covers, setup) -> None:
    reg = er.async_get(hass)
    cover = registered_cover(hass, "living_room")
    entry = await setup({}, [blind(cover, hide_original=True)])
    raw = f"{cover}_raw"
    assert subentry_of(entry).data["cover"] == raw
    assert subentry_of(entry).unique_id == raw
    assert reg.async_get(raw).hidden_by is er.RegistryEntryHider.INTEGRATION
    assert reg.async_get(cover).platform == DOMAIN
    assert entry.data["hidden_covers"]
    # The other entities keep the name people know
    assert hass.states.get("select.living_room_mode") is not None
    assert blind_of(entry, raw).object_id == "living_room"

    await reload_with(hass, entry, hide_original=False)
    assert subentry_of(entry).data["cover"] == cover
    assert subentry_of(entry).unique_id == cover
    original = reg.async_get(cover)
    assert original.platform == "demo" and original.hidden_by is None
    assert reg.async_get(f"{cover}_wrapper").platform == DOMAIN
    assert not entry.data["hidden_covers"]
    assert hass.states.get("select.living_room_mode") is not None


async def _with_settings(hass: HomeAssistant, cover: str) -> None:
    """Voice aliases, labels, an icon and exposure on the original."""
    await async_setup_component(hass, "homeassistant", {})
    lr.async_get(hass).async_create("Ground floor")
    er.async_get(hass).async_update_entity(
        cover,
        aliases=["Big window", er.COMPUTED_NAME],
        labels={"ground_floor"},
        icon="mdi:blinds",
    )
    async_expose_entity(hass, "conversation", cover, True)
    async_expose_entity(hass, "cloud.alexa", cover, False)


def _settings(hass: HomeAssistant, entity_id: str) -> tuple:
    e = er.async_get(hass).async_get(entity_id)
    return (
        list(e.aliases),
        set(e.labels),
        e.icon,
        async_should_expose(hass, "conversation", entity_id),
        async_should_expose(hass, "cloud.alexa", entity_id),
    )


ORIGINAL_SETTINGS = (
    ["Big window", er.COMPUTED_NAME],
    {"ground_floor"},
    "mdi:blinds",
    True,
    False,
)
NONE = ([], set(), None, False, False)


async def test_hiding_moves_the_settings(hass: HomeAssistant, covers, setup) -> None:
    """Aliases, labels, icon and exposure go to the paced cover with the ID,
    and come back with it, changes made since included."""
    reg = er.async_get(hass)
    cover = registered_cover(hass, "living_room")
    await _with_settings(hass, cover)
    entry = await setup({}, [blind(cover, hide_original=True)])
    raw = f"{cover}_raw"
    assert reg.async_get(cover).platform == DOMAIN
    assert _settings(hass, cover) == ORIGINAL_SETTINGS
    assert _settings(hass, raw) == NONE
    # A label target reaches the paced cover alone
    add_cover(hass, raw)  # the original's state, under its new ID
    await hass.async_block_till_done()
    covers.clear()
    await close(hass, {"label_id": "ground_floor"})
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", raw)]

    reg.async_update_entity(cover, icon="mdi:window-shutter")
    await reload_with(hass, entry, hide_original=False)
    assert _settings(hass, cover)[:2] == ORIGINAL_SETTINGS[:2]
    assert _settings(hass, cover)[2:] == ("mdi:window-shutter", True, False)
    assert _settings(hass, f"{cover}_wrapper") == NONE


async def test_removing_the_blind_gives_the_settings_back(
    hass: HomeAssistant, covers, setup
) -> None:
    cover = registered_cover(hass, "living_room")
    await _with_settings(hass, cover)
    entry = await setup({}, [blind(cover, hide_original=True)])
    hass.config_entries.async_remove_subentry(entry, subentry_of(entry).subentry_id)
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get(cover).platform == "demo"
    assert _settings(hass, cover) == ORIGINAL_SETTINGS


async def test_removing_the_integration_gives_the_settings_back(
    hass: HomeAssistant, covers, setup
) -> None:
    cover = registered_cover(hass, "living_room")
    await _with_settings(hass, cover)
    entry = await setup({}, [blind(cover, hide_original=True)])
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _settings(hass, cover) == ORIGINAL_SETTINGS


async def test_older_records_move_nothing_back(
    hass: HomeAssistant, covers, setup
) -> None:
    """Hidden before settings were moved: showing it again leaves both as
    they are."""
    cover = registered_cover(hass, "living_room")
    entry = await setup({}, [blind(cover, hide_original=True)])
    records = {
        k: {f: v for f, v in r.items() if f != "settings"}
        for k, r in entry.data["hidden_covers"].items()
    }
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "hidden_covers": records}
    )
    er.async_get(hass).async_update_entity(f"{cover}_raw", icon="mdi:blinds")
    await reload_with(hass, entry, hide_original=False)
    assert er.async_get(hass).async_get(cover).icon == "mdi:blinds"
    assert er.async_get(hass).async_get(f"{cover}_wrapper").icon is None


async def test_a_stale_unique_id_is_repaired(
    hass: HomeAssistant, covers, setup
) -> None:
    """Older versions left the unique ID at the old cover ID."""
    add_cover(hass, "cover.b")
    entry = await setup({}, [blind("cover.b")])
    sub = subentry_of(entry)
    hass.config_entries.async_update_subentry(entry, sub, unique_id="cover.b_raw")
    await hass.async_block_till_done()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert subentry_of(entry).unique_id == "cover.b"


async def test_a_users_own_hiding_stays(hass: HomeAssistant, covers, setup) -> None:
    reg = er.async_get(hass)
    cover = registered_cover(hass, "living_room")
    reg.async_update_entity(cover, hidden_by=er.RegistryEntryHider.USER)
    entry = await setup({}, [blind(cover, hide_original=True)])
    await reload_with(hass, entry, hide_original=False)
    assert reg.async_get(cover).hidden_by is er.RegistryEntryHider.USER


async def test_removing_the_blind_shows_the_original(
    hass: HomeAssistant, covers, setup
) -> None:
    reg = er.async_get(hass)
    cover = registered_cover(hass, "living_room")
    entry = await setup({}, [blind(cover, hide_original=True)])
    hass.config_entries.async_remove_subentry(entry, subentry_of(entry).subentry_id)
    await hass.async_block_till_done()
    original = reg.async_get(cover)
    assert original.platform == "demo" and original.hidden_by is None
    assert reg.async_get(f"{cover}_raw") is None


async def test_removing_the_integration_shows_the_originals(
    hass: HomeAssistant, covers, setup
) -> None:
    reg = er.async_get(hass)
    cover = registered_cover(hass, "living_room")
    entry = await setup({}, [blind(cover, hide_original=True)])
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    original = reg.async_get(cover)
    assert original.platform == "demo" and original.hidden_by is None


async def test_follows_a_rename(hass: HomeAssistant, covers, setup) -> None:
    reg = er.async_get(hass)
    cover = registered_cover(hass, "living_room")
    entry = await setup({}, [blind(cover)])
    reg.async_update_entity(cover, new_entity_id="cover.lounge")
    add_cover(hass, "cover.lounge")
    await hass.async_block_till_done()
    await wait_idle(hass, entry)
    assert subentry_of(entry).data["cover"] == "cover.lounge"
    assert subentry_of(entry).unique_id == "cover.lounge"
    assert blind_of(entry, "cover.lounge") is not None
    # The paced cover keeps its ID
    assert hass.states.get(f"{cover}_wrapper").attributes["original"] == (
        "cover.lounge"
    )


async def test_form_checks(hass: HomeAssistant, covers, setup) -> None:
    add_cover(hass, "cover.plain")  # no registry entry: can't be hidden
    taken = registered_cover(hass, "taken")
    add_cover(hass, f"{taken}_raw")
    entry = await setup({}, [blind("cover.plain")])

    async def pick(cover: str):
        r = await hass.config_entries.subentries.async_init(
            (entry.entry_id, "blind"), context={"source": SOURCE_USER}
        )
        return await hass.config_entries.subentries.async_configure(
            r["flow_id"], nest(r, {"cover": cover})
        )

    # A paced cover isn't a blind's cover
    r = await pick("cover.plain_wrapper")
    assert r["errors"] == {"cover": "own_cover"}
    # The checkbox is off by default, also where hiding can work
    r = await pick(registered_cover(hass, "free"))
    hide = next(k for k in r["data_schema"].schema if str(k) == "hide_original")
    assert hide.default() is False
    r = await pick(taken)
    assert r["step_id"] == "details"
    hide = next(k for k in r["data_schema"].schema if str(k) == "hide_original")
    assert hide.default() is False
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"cover": taken, "kind": "blind", "hide_original": True})
    )
    assert r["errors"] == {"hide_original": "raw_id_taken"}

    r = await entry.start_subentry_reconfigure_flow(
        hass, subentry_of(entry).subentry_id
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        nest(r, {"cover": "cover.plain", "kind": "blind", "hide_original": True}),
    )
    assert r["errors"] == {"hide_original": "hide_not_registered"}
