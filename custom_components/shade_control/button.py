"""Buttons: re-send and override reset per blind, re-send all."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .controller import ShadeController
from .entity import BlindEntity, ControllerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """The controller's re-send all, and two buttons per blind."""
    controller = entry.runtime_data
    async_add_entities([ResendAllButton(controller)])
    for blind in controller.blinds.values():
        async_add_entities(
            [ResendButton(blind), OverrideResetButton(blind)],
            config_subentry_id=blind.id,
        )


class ResendButton(BlindEntity, ButtonEntity):
    """Re-send the current target (and end an override)."""

    def __init__(self, blind) -> None:
        """The blind's re-send button."""
        super().__init__(blind, "button", "resend")

    async def async_press(self) -> None:
        """Re-send."""
        self.blind.resend()


class OverrideResetButton(BlindEntity, ButtonEntity):
    """End an override without re-sending anything else."""

    def __init__(self, blind) -> None:
        """The blind's override reset button."""
        super().__init__(blind, "button", "override_reset")

    async def async_press(self) -> None:
        """End the override."""
        self.blind.reset_override()


class ResendAllButton(ControllerEntity, ButtonEntity):
    """Re-send every blind's target (and end all overrides)."""

    def __init__(self, controller: ShadeController) -> None:
        """The controller's re-send all button."""
        super().__init__(controller, "button", "resend_all")

    async def async_press(self) -> None:
        """Re-send all."""
        self.controller.resend_all()
