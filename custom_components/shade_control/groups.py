"""Group covers: one cover for several blinds (docs/internals.md, Group covers).

All blinds, all awnings, the blinds of each floor (or of each area, if no
blind's area has a floor) and of each facade. A blind's facade comes from
an `orientation` attribute (degrees from north) on an entity of its sun
sensor's device, as a sun_exposure window has: within 45° of north, east,
south or west. No import from sun_exposure: any device with such an
attribute works.

A group cover shows its blinds together (closed only if all are, the mean
position and tilt) and passes each command on to their paced covers, with
the caller's context: through the send queue, and a move by hand like any
command through a paced cover. It follows blinds moving to another area or
floor; a group that loses all its blinds is removed.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    ATTR_TILT_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_SUPPORTED_FEATURES
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
)
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.start import async_at_started

from .const import DOMAIN
from .controller import ShadeController
from .entity import CONTROLLER_OBJECT_ID, ControllerEntity
from .wrapper import wrapper_entity_id, wrapper_unique_id

KIND_AWNING = "awning"
FACADES = ("north", "east", "south", "west")

# The features a group can pass on (as the paced covers do)
PASSED_ON = (
    CoverEntityFeature.OPEN
    | CoverEntityFeature.CLOSE
    | CoverEntityFeature.SET_POSITION
    | CoverEntityFeature.STOP
    | CoverEntityFeature.OPEN_TILT
    | CoverEntityFeature.CLOSE_TILT
    | CoverEntityFeature.STOP_TILT
    | CoverEntityFeature.SET_TILT_POSITION
)

# The feature a member needs for each command
NEEDS = {
    "open_cover": CoverEntityFeature.OPEN,
    "close_cover": CoverEntityFeature.CLOSE,
    "set_cover_position": CoverEntityFeature.SET_POSITION,
    "stop_cover": CoverEntityFeature.STOP,
    "open_cover_tilt": CoverEntityFeature.OPEN_TILT,
    "close_cover_tilt": CoverEntityFeature.CLOSE_TILT,
    "set_cover_tilt_position": CoverEntityFeature.SET_TILT_POSITION,
    "stop_cover_tilt": CoverEntityFeature.STOP_TILT,
}


@dataclass
class Group:
    """A group: its key (part of the entity's IDs), its name (a floor's or
    an area's) or translation key, and its blinds' IDs."""

    key: str
    name: str | None
    translation_key: str | None
    blinds: list[str] = field(default_factory=list)


def facade(orientation: float) -> str:
    """The facade an orientation faces: within 45° of north, east, south or
    west."""
    return FACADES[int(((orientation % 360) + 45) % 360 // 90)]


def orientation_entities(hass: HomeAssistant, sun_sensor: str | None) -> list[str]:
    """Where the orientation can be: the sun sensor, then the other
    entities of its device."""
    if not sun_sensor:
        return []
    entities = er.async_get(hass)
    entry = entities.async_get(sun_sensor)
    candidates = [sun_sensor]
    if entry is not None and entry.device_id:
        candidates += [
            e.entity_id
            for e in er.async_entries_for_device(entities, entry.device_id)
            if e.entity_id != sun_sensor
        ]
    return candidates


def state_orientation(state: State | None) -> float | None:
    """The orientation an entity's state has."""
    value = state.attributes.get("orientation") if state else None
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return None


def orientation(hass: HomeAssistant, sun_sensor: str | None) -> float | None:
    """The orientation on the sun sensor or an entity of its device."""
    for entity_id in orientation_entities(hass, sun_sensor):
        if (value := state_orientation(hass.states.get(entity_id))) is not None:
            return value
    return None


def cover_groups(
    hass: HomeAssistant, controller: ShadeController, orientations: Mapping[str, float]
) -> dict[str, Group]:
    """The groups now, by key; only groups with blinds. orientations: by
    blind ID."""
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)
    floors = fr.async_get(hass)
    all_blinds = Group("all_blinds", None, "all_blinds")
    all_awnings = Group("all_awnings", None, "all_awnings")
    by_floor: dict[str, Group] = {}
    by_area: dict[str, Group] = {}
    by_facade = {
        side: Group(f"facade_{side}", None, f"facade_{side}") for side in FACADES
    }
    for blind in controller.blinds.values():
        if blind.kind == KIND_AWNING:
            all_awnings.blinds.append(blind.id)
            continue
        all_blinds.blinds.append(blind.id)
        device = devices.async_get_device_by_identifier(
            (DOMAIN, blind.id), controller.entry.entry_id
        )
        area = (
            areas.async_get_area(device.area_id) if device and device.area_id else None
        )
        if area is not None:
            group = by_area.setdefault(
                area.id, Group(f"area_{area.id}", area.name, None)
            )
            group.blinds.append(blind.id)
            if area.floor_id and (floor := floors.async_get_floor(area.floor_id)):
                group = by_floor.setdefault(
                    floor.floor_id, Group(f"floor_{floor.floor_id}", floor.name, None)
                )
                group.blinds.append(blind.id)
        angle = orientations.get(blind.id)
        if angle is not None:
            by_facade[facade(angle)].blinds.append(blind.id)
    # Floors if any blind's area has one, else areas (as the dashboard does)
    places = by_floor if by_floor else by_area
    groups = [all_blinds, all_awnings, *places.values(), *by_facade.values()]
    return {g.key: g for g in groups if g.blinds}


class GroupCover(ControllerEntity, CoverEntity):
    """Several blinds as one cover; commands go to their paced covers."""

    def __init__(self, controller: ShadeController, group: Group) -> None:
        """A cover of the controller."""
        super().__init__(controller, "cover", f"group_{group.key}")
        self.entity_id = f"cover.{CONTROLLER_OBJECT_ID}_{group.key}"
        self._attr_translation_key = group.translation_key
        if group.name is not None:
            self._attr_name = group.name
        self.cover_group = group
        self._unsub: Callable[[], None] | None = None

    @property
    def members(self) -> list[str]:
        """The paced covers' entity IDs: as registered (a user may rename
        them), else the ID they get."""
        registry = er.async_get(self.hass)
        blinds = self.controller.blinds
        return [
            registry.async_get_entity_id("cover", DOMAIN, wrapper_unique_id(blind_id))
            or wrapper_entity_id(
                self.controller.entry, blind_id, blinds[blind_id].cover
            )
            for blind_id in self.cover_group.blinds
            if blind_id in blinds
        ]

    def _states(self) -> list[State]:
        return [
            state
            for entity_id in self.members
            if (state := self.hass.states.get(entity_id)) is not None
            and state.state not in ("unavailable", "unknown")
        ]

    @callback
    def update_group(self, group: Group) -> None:
        """New members (a blind moved, or a floor was renamed)."""
        self.cover_group = group
        if group.name is not None:
            self._attr_name = group.name
        self._follow()
        self.async_write_ha_state()

    @callback
    def _follow(self) -> None:
        if self._unsub:
            self._unsub()
        self._unsub = async_track_state_change_event(
            self.hass, self.members, self._on_member
        )

    @callback
    def _on_member(self, event: Event) -> None:
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Follow the members."""
        await super().async_added_to_hass()
        self._follow()

    async def async_will_remove_from_hass(self) -> None:
        """Stop following."""
        if self._unsub:
            self._unsub()
            self._unsub = None

    @property
    def available(self) -> bool:
        """Available while any member is."""
        return bool(self._states())

    @property
    def supported_features(self) -> CoverEntityFeature:
        """What any member supports."""
        features = 0
        for state in self._states():
            features |= int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0))
        return CoverEntityFeature(features) & PASSED_ON

    @property
    def device_class(self) -> CoverDeviceClass | None:
        """The members' device class, if they share one."""
        classes = {state.attributes.get("device_class") for state in self._states()}
        if len(classes) == 1 and (value := classes.pop()):
            try:
                return CoverDeviceClass(value)
            except ValueError:
                return None
        return None

    @property
    def is_closed(self) -> bool | None:
        """Closed while all members are."""
        states = self._states()
        if not states:
            return None
        return all(state.state == "closed" for state in states)

    @property
    def is_opening(self) -> bool:
        """While any member opens."""
        return any(state.state == "opening" for state in self._states())

    @property
    def is_closing(self) -> bool:
        """While any member closes."""
        return any(state.state == "closing" for state in self._states())

    def _mean(self, attribute: str) -> int | None:
        values = [
            value
            for state in self._states()
            if isinstance(value := state.attributes.get(attribute), int | float)
        ]
        return round(sum(values) / len(values)) if values else None

    @property
    def current_cover_position(self) -> int | None:
        """The members' mean position."""
        return self._mean("current_position")

    @property
    def current_cover_tilt_position(self) -> int | None:
        """The members' mean tilt."""
        return self._mean("current_tilt_position")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The members, as Home Assistant's groups list them."""
        return {ATTR_ENTITY_ID: self.members}

    async def _send(self, service: str, data: dict[str, Any] | None = None) -> None:
        """To the members that support it, as the caller (a move by hand)."""
        need = NEEDS[service]
        targets = [
            state.entity_id
            for state in self._states()
            if int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0)) & need
        ]
        if not targets:
            return
        await self.hass.services.async_call(
            "cover",
            service,
            {ATTR_ENTITY_ID: targets, **(data or {})},
            blocking=True,
            context=self._context,
        )

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the members."""
        await self._send("open_cover")

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the members."""
        await self._send("close_cover")

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Move the members to a position."""
        await self._send("set_cover_position", {ATTR_POSITION: kwargs[ATTR_POSITION]})

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the members."""
        await self._send("stop_cover")

    async def async_open_cover_tilt(self, **kwargs: Any) -> None:
        """Open the members' slats."""
        await self._send("open_cover_tilt")

    async def async_close_cover_tilt(self, **kwargs: Any) -> None:
        """Close the members' slats."""
        await self._send("close_cover_tilt")

    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        """Set the members' slats."""
        await self._send(
            "set_cover_tilt_position",
            {ATTR_TILT_POSITION: kwargs[ATTR_TILT_POSITION]},
        )

    async def async_stop_cover_tilt(self, **kwargs: Any) -> None:
        """Stop the members' slats."""
        await self._send("stop_cover_tilt")


class GroupManager:
    """Keeps the group covers in step with the blinds' areas and floors and
    their windows' orientations."""

    def __init__(self, hass: HomeAssistant, controller: ShadeController, add) -> None:
        """add: the platform's async_add_entities."""
        self.hass = hass
        self.controller = controller
        self.add = add
        self.entities: dict[str, GroupCover] = {}
        # Each blind's last known orientation: its window's entities may come
        # after ours at start-up, or be unavailable for a while
        self._orientations: dict[str, float] = {}
        self._watched: set[str] = set()
        self._unwatch: Callable[[], None] | None = None

    @callback
    def start(self) -> list[Callable[[], None]]:
        """Add the groups; follow the registries and the orientations.
        Returns the unsubscribers."""
        self.refresh()
        return [
            self.hass.bus.async_listen(event, self._on_registry)
            for event in (
                dr.EVENT_DEVICE_REGISTRY_UPDATED,
                ar.EVENT_AREA_REGISTRY_UPDATED,
                fr.EVENT_FLOOR_REGISTRY_UPDATED,
            )
        ] + [async_at_started(self.hass, self._on_started), self._stop_watching]

    @callback
    def _on_registry(self, event: Event) -> None:
        self.refresh()

    @callback
    def _on_started(self, hass: HomeAssistant) -> None:
        """Every integration is set up now."""
        self.refresh()

    @callback
    def _on_window(self, event: Event[EventStateChangedData]) -> None:
        """An entity of a window: refresh if its orientation came or changed."""
        new = state_orientation(event.data["new_state"])
        if new is not None and new != state_orientation(event.data["old_state"]):
            self.refresh()

    @callback
    def _stop_watching(self) -> None:
        if self._unwatch:
            self._unwatch()
            self._unwatch = None

    @callback
    def _read_orientations(self) -> None:
        """Read the orientations and follow the entities that can have one."""
        watched: set[str] = set()
        for blind in self.controller.blinds.values():
            sun_sensor = blind.inputs().get("sun_sensor")
            watched.update(orientation_entities(self.hass, sun_sensor))
            if (angle := orientation(self.hass, sun_sensor)) is not None:
                self._orientations[blind.id] = angle
        if watched != self._watched:
            self._stop_watching()
            self._watched = watched
            if watched:
                self._unwatch = async_track_state_change_event(
                    self.hass, watched, self._on_window
                )

    @callback
    def refresh(self) -> None:
        """Add new groups, update the others, remove empty ones."""
        self._read_orientations()
        groups = cover_groups(self.hass, self.controller, self._orientations)
        new = [
            GroupCover(self.controller, group)
            for key, group in groups.items()
            if key not in self.entities
        ]
        for key, entity in list(self.entities.items()):
            if key not in groups:
                del self.entities[key]
                registry = er.async_get(self.hass)
                if entity.entity_id and registry.async_get(entity.entity_id):
                    registry.async_remove(entity.entity_id)
                else:
                    self.hass.async_create_task(entity.async_remove())
            elif groups[key].blinds != entity.cover_group.blinds or (
                groups[key].name != entity.cover_group.name
            ):
                if entity.hass is not None:
                    entity.update_group(groups[key])
                else:
                    entity.cover_group = groups[key]
        for entity in new:
            self.entities[entity.cover_group.key] = entity
        if new:
            self.add(new)
