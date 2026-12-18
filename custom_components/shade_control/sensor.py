"""The target sensor of each blind: what the rules ask for, and why."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_AWNING, RULE_ID, RULE_NAME, SIMULATED, TARGET_STATES
from .controller import ShadeController
from .entity import BlindEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[ShadeController],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """One target sensor per blind."""
    for blind in entry.runtime_data.blinds.values():
        async_add_entities([TargetSensor(blind)], config_subentry_id=blind.id)


def _row_name(index: int, rule: dict[str, Any]) -> str:
    return f"{index + 1}. {rule.get(RULE_NAME) or rule[RULE_ID]}"


class TargetSensor(BlindEntity, SensorEntity):
    """open / closed / shade / protected / hold, with the winning rule and
    a trace of every rule as attributes. While a "simulation" row applies,
    the target with "_simulation" added (closed_simulation): nothing is
    sent."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = TARGET_STATES
    # The rule list changes rarely: not stored with every change of the target
    _unrecorded_attributes = frozenset({"rows"})

    def __init__(self, blind) -> None:
        """The blind's target; an awning's says in and out."""
        super().__init__(blind, "sensor", "target")
        if blind.kind == KIND_AWNING:
            self._attr_translation_key = "awning_target"

    @property
    def native_value(self) -> str:
        """The current target, or the simulated one."""
        blind = self.blind
        if blind.decision.simulation is not None:
            return blind.target + SIMULATED
        return blind.target

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Why: the winning rule, every rule's state and the rows, the
        inputs, the last command."""
        blind = self.blind
        decision = blind.decision
        rule = decision.rule
        attributes: dict[str, Any] = {
            "rule": (
                _row_name(decision.index, rule)
                if rule is not None and decision.index is not None
                else None
            ),
            "trace": blind.trace(),
            # The blind's rows as stored, in the trace's order (for the
            # dashboard's why card: when each applies and its target)
            "rows": [
                {k: v for k, v in rule.items() if k != RULE_ID} for rule in blind.rules
            ],
            **(
                {"simulation": _row_name(*decision.simulation)}
                if decision.simulation is not None
                else {}
            ),
            "reason": blind.reason,
            "inputs": blind.inputs(),
            "pending_until": blind.pending_until(),
            "last_command": blind.last_command,
            "last_command_at": blind.last_command_at,
        }
        if blind.errors:
            attributes["errors"] = blind.errors
        if blind.test is not None:
            attributes["test"] = {**blind.test.as_dict(), "until": blind.test_until}
        if blind.tilt_info is not None:
            attributes["profile_angle"] = blind.profile_angle
            attributes["cutoff_angle"] = (
                None
                if blind.tilt_info.cutoff is None
                else round(blind.tilt_info.cutoff, 1)
            )
            attributes["tilt_target"] = blind.tilt_info.tilt
            if blind.tilt_info.steps_closed is not None:
                attributes["tilt_steps_closed"] = blind.tilt_info.steps_closed
                attributes["tilt_steps"] = blind.tilt_steps
        return attributes
