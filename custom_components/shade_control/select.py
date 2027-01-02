"""The mode select of each blind, and the controller's season select."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_AWNING, MODES, SEASONS
from .controller import ShadeController
from .entity import BlindEntity, ControllerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """The season select, and one mode select per blind."""
    async_add_entities([SeasonSelect(entry.runtime_data)])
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


class SeasonSelect(ControllerEntity, SelectEntity):
    """auto / no_shading / shading / heat: both seasons as the sensors say,
    or set by hand until auto is selected again (kept across restarts)."""

    _attr_options = list(SEASONS)

    def __init__(self, controller: ShadeController) -> None:
        """The controller's season."""
        super().__init__(controller, "select", "season")

    @property
    def current_option(self) -> str:
        """The season set, or auto."""
        return self.controller.season_mode

    async def async_select_option(self, option: str) -> None:
        """Set the seasons, or leave them to the sensors."""
        self.controller.set_season_mode(option)

    async def async_set_mode_service(self, mode: str, send: bool = True) -> None:
        """shade_control.set_mode is for blinds: nothing to do here (the
        target all includes this select)."""

    async def async_resend_service(self) -> None:
        """shade_control.resend is for blinds, as set_mode."""
