"""The paced cover of each blind (docs/paced-covers.md, details in docs/internals.md).

It shows the original cover's state and sends its commands through the
send queue, so HA's own grouping (cover groups, area and floor targets,
labels) gets the pause between commands. A command through it is a manual
command: it starts an override, as a wall switch would (blind.py,
manual_command). Its ID depends on hiding the original (wrapper.py).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    ATTR_TILT_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_SUPPORTED_FEATURES
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .controller import ShadeController
from .entity import BlindEntity
from .groups import GroupManager
from .wrapper import WRAPPER_KEY, wrapper_entity_id

# The features the paced cover can pass on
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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """One paced cover per blind, and the group covers (groups.py)."""
    for blind in entry.runtime_data.blinds.values():
        async_add_entities([PacedCover(blind)], config_subentry_id=blind.id)
    manager = GroupManager(hass, entry.runtime_data, async_add_entities)
    for unsub in manager.start():
        entry.async_on_unload(unsub)


class PacedCover(BlindEntity, CoverEntity):
    """The original cover's state; its commands go through the send queue."""

    def __init__(self, blind) -> None:
        """Named like the blind (the device), with its own ID."""
        super().__init__(blind, "cover", WRAPPER_KEY)
        self._attr_name = None
        self._attr_translation_key = None
        self.entity_id = wrapper_entity_id(
            blind.controller.entry, blind.id, blind.cover
        )

    async def async_added_to_hass(self) -> None:
        """Follow the blind and the original cover."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self.blind.cover], self._on_original
            )
        )

    @callback
    def _on_original(self, event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    @property
    def _original(self) -> State | None:
        return self.hass.states.get(self.blind.cover)

    @property
    def available(self) -> bool:
        """Available while the original is."""
        return self.blind.cover_available()

    @property
    def supported_features(self) -> CoverEntityFeature:
        """The original's features."""
        state = self._original
        features = int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0)) if state else 0
        return CoverEntityFeature(features) & PASSED_ON

    @property
    def device_class(self) -> CoverDeviceClass | None:
        """The original's device class."""
        state = self._original
        value = state.attributes.get(ATTR_DEVICE_CLASS) if state else None
        try:
            return CoverDeviceClass(value) if value else None
        except ValueError:
            return None

    @property
    def is_closed(self) -> bool | None:
        """Closed as the original is."""
        state = self._original
        if state is None or state.state not in ("open", "closed", "opening", "closing"):
            return None
        return state.state == "closed"

    @property
    def is_opening(self) -> bool:
        """Opening as the original is."""
        state = self._original
        return state is not None and state.state == "opening"

    @property
    def is_closing(self) -> bool:
        """Closing as the original is."""
        state = self._original
        return state is not None and state.state == "closing"

    @property
    def current_cover_position(self) -> int | None:
        """The original's position."""
        state = self._original
        return state.attributes.get("current_position") if state else None

    @property
    def current_cover_tilt_position(self) -> int | None:
        """The original's tilt."""
        state = self._original
        return state.attributes.get("current_tilt_position") if state else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The original cover's ID."""
        return {"original": self.blind.cover}

    def _send(self, service: str, data: dict[str, Any] | None = None) -> None:
        self.blind.manual_command(service, data or {}, self._context)

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Queue open."""
        self._send("open_cover")

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Queue close."""
        self._send("close_cover")

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Queue a position."""
        self._send("set_cover_position", {"position": int(kwargs[ATTR_POSITION])})

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop at once, past the queue."""
        self._send("stop_cover")

    async def async_open_cover_tilt(self, **kwargs: Any) -> None:
        """Queue tilt open."""
        self._send("open_cover_tilt")

    async def async_close_cover_tilt(self, **kwargs: Any) -> None:
        """Queue tilt close."""
        self._send("close_cover_tilt")

    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        """Queue a tilt."""
        self._send(
            "set_cover_tilt_position",
            {"tilt_position": int(kwargs[ATTR_TILT_POSITION])},
        )

    async def async_stop_cover_tilt(self, **kwargs: Any) -> None:
        """Stop the tilt at once, past the queue."""
        self._send("stop_cover_tilt")
