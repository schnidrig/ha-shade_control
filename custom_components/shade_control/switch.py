"""The master switch."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .controller import ShadeController
from .entity import ControllerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """The controller's master switch."""
    async_add_entities([MasterSwitch(entry.runtime_data)])


class MasterSwitch(ControllerEntity, SwitchEntity):
    """Off: no commands except wind protection. On: re-send every blind.

    Its state is kept in the controller's store across restarts.
    """

    def __init__(self, controller: ShadeController) -> None:
        """The master switch."""
        super().__init__(controller, "switch", "automation")

    @property
    def is_on(self) -> bool:
        """Whether automation is on."""
        return self.controller.master_on

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The entities the rows look at, for dashboards."""
        return {"rule_inputs": self.controller.rule_inputs()}

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn automation on and re-send every blind."""
        self.controller.set_master(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn automation off."""
        self.controller.set_master(False)
