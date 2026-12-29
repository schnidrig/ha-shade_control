"""Paced covers: the entity IDs of each blind's paced cover and its
original, and hiding the original (docs/paced-covers.md, details in docs/internals.md).

Each blind has a paced cover (cover.py) that sends through the send queue.
With *Hide the original cover*, the original is renamed (cover.x ->
cover.x_raw) and hidden, and the paced cover takes its ID; area and floor
targets skip hidden entities, so they reach only the paced cover. The
original's voice aliases, labels, icon and voice assistant exposure move
to the paced cover with its ID, and back when it is shown again. Without
it, the paced cover is cover.x_wrapper.

The blind's cover setting always holds the original's current ID. Each
original shade_control renamed has a record in the controller entry's data
(DATA_HIDDEN), by blind: the ID it had, its registry entry id, whether
shade_control hid it, and the settings it moved (older records have none:
nothing was moved for them, nothing is moved back). apply_hiding() runs
before the blinds are set up and brings the registry in line with the
settings: it hides what should be hidden and puts back what shouldn't (the
setting turned off, the blind or its cover changed, the blind removed).
restore_all() puts every original back when the integration is removed.
"""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.components.homeassistant.const import DATA_EXPOSED_ENTITIES
from homeassistant.components.homeassistant.exposed_entities import (
    KNOWN_ASSISTANTS,
    async_expose_entity,
    async_should_expose,
)
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_COVER,
    CONF_HIDE_ORIGINAL,
    DATA_HIDDEN,
    DOMAIN,
    RAW_SUFFIX,
    SUBENTRY_BLIND,
    WRAPPER_SUFFIX,
)

_LOGGER = logging.getLogger(__name__)

WRAPPER_KEY = "paced"  # the paced cover's unique id: <blind id>_paced

# Form errors (translations: config_subentries.blind.error)
ERROR_OWN_COVER = "own_cover"
ERROR_NOT_REGISTERED = "hide_not_registered"
ERROR_RAW_TAKEN = "raw_id_taken"
ERROR_WRAPPER_TAKEN = "wrapper_id_taken"


def wrapper_unique_id(blind_id: str) -> str:
    """The paced cover's unique id."""
    return f"{blind_id}_{WRAPPER_KEY}"


def _records(entry: ConfigEntry) -> dict[str, dict[str, Any]]:
    return dict(entry.data.get(DATA_HIDDEN) or {})


def public_id(entry: ConfigEntry, blind_id: str, cover: str) -> str:
    """The ID people know the cover by: the original's own, or the one it
    had before shade_control hid it (now the paced cover's)."""
    record = _records(entry).get(blind_id)
    return record["original"] if record else cover


def wrapper_entity_id(entry: ConfigEntry, blind_id: str, cover: str) -> str:
    """The paced cover's ID: the original's old one if hidden, else
    <cover>_wrapper."""
    record = _records(entry).get(blind_id)
    return record["original"] if record else cover + WRAPPER_SUFFIX


def _available(hass: HomeAssistant, entity_id: str) -> bool:
    return not er.async_get(hass).async_is_registered(
        entity_id
    ) and hass.states.async_available(entity_id)


def _rename(hass: HomeAssistant, entity_id: str, new_id: str, **changes: Any) -> None:
    """Rename a registry entry, and free its old ID at once: a loaded entity
    moves its state over only a moment later, and the old ID is needed now."""
    er.async_get(hass).async_update_entity(entity_id, new_entity_id=new_id, **changes)
    if hass.states.get(entity_id) is not None:
        hass.states.async_remove(entity_id)


def _take_settings(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Take an entity's voice aliases, labels, icon and voice assistant
    exposure off it (to move them to another entity); as stored."""
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None:
        return {}
    settings: dict[str, Any] = {
        # The computed name (the entity's own name) is stored as None
        "aliases": [a if isinstance(a, str) else None for a in entry.aliases],
        "labels": sorted(entry.labels),
        "icon": entry.icon,
    }
    registry.async_update_entity(entity_id, aliases=[], labels=set(), icon=None)
    if DATA_EXPOSED_ENTITIES in hass.data:
        settings["exposed"] = {
            assistant: async_should_expose(hass, assistant, entity_id)
            for assistant in KNOWN_ASSISTANTS
        }
        for assistant in KNOWN_ASSISTANTS:
            async_expose_entity(hass, assistant, entity_id, False)
    return settings


def _give_settings(
    hass: HomeAssistant, entity_id: str, settings: Mapping[str, Any]
) -> None:
    """Add settings taken with _take_settings to an entity (it keeps its own)."""
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None or not settings:
        return
    given = [
        er.COMPUTED_NAME if a is None else a for a in settings.get("aliases") or []
    ]
    aliases = list(entry.aliases)
    if aliases in ([], [er.COMPUTED_NAME]):
        aliases = given or aliases  # only the entity's own name so far
    else:
        aliases += [a for a in given if a not in aliases]
    registry.async_update_entity(
        entity_id,
        aliases=aliases,
        labels=set(entry.labels) | set(settings.get("labels") or []),
        icon=entry.icon or settings.get("icon"),
    )
    if DATA_EXPOSED_ENTITIES in hass.data:
        for assistant, exposed in (settings.get("exposed") or {}).items():
            if assistant in KNOWN_ASSISTANTS:
                async_expose_entity(hass, assistant, entity_id, bool(exposed))


def _hidden_cover(hass: HomeAssistant, record: Mapping[str, Any] | None) -> str | None:
    """The current ID of a hidden original, or None if it's gone."""
    if not record:
        return None
    entry = er.async_get(hass).async_get(record["entry"])
    return entry.entity_id if entry else None


@callback
def check_ids(
    hass: HomeAssistant,
    entry: ConfigEntry,
    blind_id: str | None,
    cover: str,
    hide: bool,
) -> str | None:
    """Why a blind's cover and hiding choice can't be saved (an error key),
    or None."""
    registry = er.async_get(hass)
    original = registry.async_get(cover)
    if original is not None and original.platform == DOMAIN:
        return ERROR_OWN_COVER
    record = _records(entry).get(blind_id) if blind_id else None
    wrapper = (
        registry.async_get_entity_id("cover", DOMAIN, wrapper_unique_id(blind_id))
        if blind_id
        else None
    )
    if record and _hidden_cover(hass, record) == cover:
        if hide:
            return None  # stays as it is
        # Shown again: the paced cover moves to <original>_wrapper
        target = record["original"] + WRAPPER_SUFFIX
        return None if _available(hass, target) else ERROR_WRAPPER_TAKEN
    if hide:
        if original is None:
            return ERROR_NOT_REGISTERED
        return None if _available(hass, cover + RAW_SUFFIX) else ERROR_RAW_TAKEN
    target = cover + WRAPPER_SUFFIX
    if target == wrapper or _available(hass, target):
        return None
    return ERROR_WRAPPER_TAKEN


@callback
def can_hide(hass: HomeAssistant, cover: str) -> bool:
    """Whether a new blind's original can be hidden (the default then)."""
    original = er.async_get(hass).async_get(cover)
    return (
        original is not None
        and original.platform != DOMAIN
        and _available(hass, cover + RAW_SUFFIX)
    )


def _blinds(entry: ConfigEntry) -> dict[str, ConfigSubentry]:
    return {
        s.subentry_id: s
        for s in entry.subentries.values()
        if s.subentry_type == SUBENTRY_BLIND
    }


@callback
def apply_hiding(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Hide and rename the originals of blinds set to hide them; put back
    those that shouldn't be hidden any more. Before the blinds are set up:
    it updates their cover setting, which reloads nothing then."""
    records = _records(entry)
    blinds = _blinds(entry)
    changed = False
    for blind_id, record in list(records.items()):
        subentry = blinds.get(blind_id)
        current = _hidden_cover(hass, record)
        if (
            subentry is not None
            and subentry.data.get(CONF_HIDE_ORIGINAL)
            and current is not None
            and current == subentry.data.get(CONF_COVER)
        ):
            continue
        _show(hass, entry, blind_id, record, subentry)
        del records[blind_id]
        changed = True
    for blind_id, subentry in blinds.items():
        if blind_id in records or not subentry.data.get(CONF_HIDE_ORIGINAL):
            continue
        if (record := _hide(hass, entry, blind_id, subentry)) is not None:
            records[blind_id] = record
            changed = True
    if changed:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, DATA_HIDDEN: records}
        )
    for subentry in _blinds(entry).values():
        # Older versions left the unique ID behind when they renamed
        cover = subentry.data.get(CONF_COVER)
        if cover and subentry.unique_id != cover and not _cover_in_use(entry, cover):
            hass.config_entries.async_update_subentry(entry, subentry, unique_id=cover)


def _cover_in_use(entry: ConfigEntry, cover: str) -> bool:
    """Another subentry has this unique ID already."""
    return any(s.unique_id == cover for s in entry.subentries.values())


def _set_cover(
    hass: HomeAssistant, entry: ConfigEntry, subentry: ConfigSubentry, cover: str
) -> None:
    """A blind's cover setting is renamed; its unique ID follows."""
    changes: dict[str, Any] = {"data": {**subentry.data, CONF_COVER: cover}}
    if not _cover_in_use(entry, cover):
        changes["unique_id"] = cover
    hass.config_entries.async_update_subentry(entry, subentry, **changes)


def _hide(
    hass: HomeAssistant, entry: ConfigEntry, blind_id: str, subentry: ConfigSubentry
) -> dict[str, Any] | None:
    """Rename and hide a blind's original; the paced cover takes its ID.
    The record, or None if it can't be done."""
    registry = er.async_get(hass)
    cover = subentry.data[CONF_COVER]
    original = registry.async_get(cover)
    if original is None or original.platform == DOMAIN:
        _LOGGER.warning(
            "%s can't be hidden: it has no unique ID (or it's a paced cover)", cover
        )
        return None
    raw = cover + RAW_SUFFIX
    if not _available(hass, raw):
        _LOGGER.warning("%s can't be hidden: %s is taken", cover, raw)
        return None
    hid = original.hidden_by is None  # a user's own hiding stays theirs
    if hid:
        _rename(hass, cover, raw, hidden_by=er.RegistryEntryHider.INTEGRATION)
    else:
        _rename(hass, cover, raw)
    wrapper = registry.async_get_entity_id("cover", DOMAIN, wrapper_unique_id(blind_id))
    if wrapper is None:
        # A new blind: its paced cover's entry is made now, so that the
        # original's settings can move to it
        wrapper = registry.async_get_or_create(
            "cover",
            DOMAIN,
            wrapper_unique_id(blind_id),
            config_entry=entry,
            config_subentry_id=blind_id,
            suggested_object_id=cover.split(".", 1)[1],
        ).entity_id
    elif wrapper != cover:
        _rename(hass, wrapper, cover)
        wrapper = cover
    settings = _take_settings(hass, raw)
    _give_settings(hass, wrapper, settings)
    _set_cover(hass, entry, subentry, raw)
    _LOGGER.info("%s hidden as %s; its paced cover is %s now", cover, raw, wrapper)
    return {"original": cover, "entry": original.id, "hid": hid, "settings": settings}


def _show(
    hass: HomeAssistant,
    entry: ConfigEntry,
    blind_id: str,
    record: Mapping[str, Any],
    subentry: ConfigSubentry | None,
) -> None:
    """Give a hidden original its ID back and show it again; the paced
    cover moves to <original>_wrapper (or goes, with its blind)."""
    registry = er.async_get(hass)
    old_id = record["original"]
    wrapper = registry.async_get_entity_id("cover", DOMAIN, wrapper_unique_id(blind_id))
    settings: Mapping[str, Any] | None = None
    if "settings" in record:
        # The paced cover's settings now (changed since, perhaps), or, if it's
        # gone with its blind, those that were moved
        settings = (_take_settings(hass, wrapper) if wrapper else None) or record[
            "settings"
        ]
    if wrapper == old_id:
        target = old_id + WRAPPER_SUFFIX
        if subentry is not None and _available(hass, target):
            _rename(hass, wrapper, target)
        else:
            # The blind is gone (or the name is taken): it gets a new one
            registry.async_remove(wrapper)
            if hass.states.get(wrapper) is not None:
                hass.states.async_remove(wrapper)
    original = registry.async_get(record["entry"])
    if original is None:
        return
    current = original.entity_id
    new_id = current
    if current != old_id:
        if _available(hass, old_id):
            new_id = old_id
        else:
            _LOGGER.warning("%s can't get its ID %s back: it's taken", current, old_id)
    changes: dict[str, Any] = {}
    if record.get("hid") and original.hidden_by == er.RegistryEntryHider.INTEGRATION:
        changes["hidden_by"] = None
    if new_id != current:
        _rename(hass, current, new_id, **changes)
    elif changes:
        registry.async_update_entity(current, **changes)
    if settings:
        _give_settings(hass, new_id, settings)
    if subentry is not None and subentry.data.get(CONF_COVER) == current:
        _set_cover(hass, entry, subentry, new_id)
    _LOGGER.info("%s shown again as %s", current, new_id)


@callback
def restore_all(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Put every hidden original back (the integration is being removed)."""
    for blind_id, record in _records(entry).items():
        _show(hass, entry, blind_id, record, None)


@callback
def follow_rename(hass: HomeAssistant, entry: ConfigEntry, old: str, new: str) -> None:
    """An entity was renamed: a blind whose cover it is follows (and the
    entry reloads)."""
    for subentry in _blinds(entry).values():
        if subentry.data.get(CONF_COVER) == old:
            _set_cover(hass, entry, subentry, new)
