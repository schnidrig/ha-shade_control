"""The mode select of each blind, and an awning's strategy select."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_AWNING, MODES, STRATEGY_AUTO, STRATEGY_CHOICES
from .controller import ShadeController
from .entity import BlindEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """One mode select per blind; awnings also get a strategy select."""
    for blind in entry.runtime_data.blinds.values():
        entities: list[SelectEntity] = [ModeSelect(blind)]
        if blind.kind == KIND_AWNING:
            entities.append(StrategySelect(blind))
        async_add_entities(entities, config_subentry_id=blind.id)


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

    async def async_set_awning_strategy_service(self, strategy: str) -> None:
        """shade_control.set_awning_strategy: for the strategy select."""


class StrategySelect(BlindEntity, SelectEntity):
    """An awning's strategy: auto (the strategy rows) or one of the four.

    Like a mode, choosing always re-sends, even the same one.
    """

    _attr_options = STRATEGY_CHOICES

    def __init__(self, blind) -> None:
        """The awning's strategy."""
        super().__init__(blind, "select", "awning_strategy")

    @property
    def current_option(self) -> str:
        """The strategy chosen (auto, or one of the four)."""
        return self.blind.strategy_choice

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The strategy that applies, and with auto the row that chose it."""
        attributes: dict[str, Any] = {"strategy": self.blind.strategy}
        if self.blind.strategy_choice == STRATEGY_AUTO:
            attributes["row"] = self.blind.strategy_row
        return attributes

    async def async_select_option(self, option: str) -> None:
        """Choose the strategy and re-send."""
        self.blind.set_strategy(option)

    async def async_set_awning_strategy_service(self, strategy: str) -> None:
        """shade_control.set_awning_strategy."""
        self.blind.set_strategy(strategy)

    async def async_set_mode_service(self, mode: str, send: bool = True) -> None:
        """shade_control.set_mode: for the mode select."""

    async def async_resend_service(self) -> None:
        """shade_control.resend: for the mode select."""
