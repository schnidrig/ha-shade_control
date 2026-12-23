"""The master switch, and Ignore the awning of blinds behind an awning."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_OPEN_LIMIT_AWNING_SENSOR, KIND_AWNING
from .controller import ShadeController
from .entity import BlindEntity, ControllerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """The controller's master switch; a blind behind an awning (with the
    open-limit sensor with awning) gets Ignore the awning."""
    async_add_entities([MasterSwitch(entry.runtime_data)])
    for blind in entry.runtime_data.blinds.values():
        if blind.kind != KIND_AWNING and blind.settings.get(
            CONF_OPEN_LIMIT_AWNING_SENSOR
        ):
            async_add_entities([IgnoreAwningSwitch(blind)], config_subentry_id=blind.id)


class MasterSwitch(ControllerEntity, SwitchEntity):
    """Off: no commands except wind protection. On: re-send every blind.

    Its state is kept in the controller's store across restarts.
    """

    def __init__(self, controller: ShadeController) -> None:
        """The master switch, and Ignore the awning of blinds behind an awning."""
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


class IgnoreAwningSwitch(BlindEntity, SwitchEntity):
    """On: the blind's lift follows the open limit without its awnings,
    wherever they are. Off: with them, unless the winning row's own shade
    action says to ignore them. Kept across restarts."""

    def __init__(self, blind) -> None:
        """The blind's Ignore the awning."""
        super().__init__(blind, "switch", "ignore_awning")

    @property
    def is_on(self) -> bool:
        """Whether the blind ignores its awnings."""
        return self.blind.ignore_awning

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Ignore the awnings."""
        self.blind.set_ignore_awning(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Count the awnings' shade again."""
        self.blind.set_ignore_awning(False)
