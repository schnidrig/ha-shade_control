"""The mode select of each blind."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_AWNING, MODES
from .controller import ShadeController
from .entity import BlindEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """One mode select per blind."""
    for blind in entry.runtime_data.blinds.values():
        async_add_entities([ModeSelect(blind)], config_subentry_id=blind.id)


class ModeSelect(BlindEntity, SelectEntity):
    """manual / open / closed / shade / auto.

    Selecting a mode always re-sends its target, even the same mode.
    """

    _attr_options = MODES

    def __init__(self, blind) -> None:
        """The blind's mode; an awning's says in and out."""
        super().__init__(blind, "select", "mode")
        if blind.kind == KIND_AWNING:
            self._attr_translation_key = "awning_mode"

    @property
    def current_option(self) -> str:
        """The blind's mode."""
        return self.blind.mode

    async def async_select_option(self, option: str) -> None:
        """Set the mode and re-send."""
        self.blind.set_mode(option)

    async def async_set_mode_service(self, mode: str, send: bool = True) -> None:
        """shade_control.set_mode."""
        self.blind.set_mode(mode, send)

    async def async_resend_service(self) -> None:
        """shade_control.resend."""
        self.blind.resend()
