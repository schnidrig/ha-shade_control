"""Shared test fixtures: covers that record their calls, and a helper that
sets up the controller with some blinds."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shade_control import (
    blind as blind_module,
    controller as controller_module,
)
from custom_components.shade_control.const import DOMAIN, SUBENTRY_BLIND
from homeassistant.components.cover import DATA_COMPONENT as COVER_COMPONENT
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import section
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.target import (
    TargetSelection,
    async_extract_referenced_entity_ids,
)
from homeassistant.setup import async_setup_component

# open, close, set position, stop, set tilt position
FEATURES = 1 | 2 | 4 | 8 | 128
FEATURES_NO_TILT = 1 | 2 | 4 | 8


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load integrations from custom_components/."""
    return


@pytest.fixture(autouse=True)
def fast_tilt_sequence():
    """No grace time before looking whether a cover has stopped."""
    with (
        patch.object(controller_module, "STILL_GRACE", 0),
        patch.object(controller_module, "STILL_POLL", 0.01),
        patch.object(controller_module, "SETTLE_PAUSE", 0),
    ):
        yield


@pytest.fixture(autouse=True)
def no_move_quiet(request):
    """A hand move ends as soon as the cover stops (tests marked
    real_move_quiet keep the quiet time)."""
    if request.node.get_closest_marker("real_move_quiet"):
        yield
        return
    with patch.object(blind_module, "MOVE_QUIET", timedelta(0)):
        yield


@dataclass
class Call:
    """A recorded cover call."""

    service: str
    entity_id: str
    data: dict[str, Any]
    at: float  # loop time
    context_id: str


# Cover actions and the cover entity method each calls
COVER_METHODS = {
    "open_cover": "async_open_cover",
    "close_cover": "async_close_cover",
    "stop_cover": "async_stop_cover",
    "set_cover_position": "async_set_cover_position",
    "open_cover_tilt": "async_open_cover_tilt",
    "close_cover_tilt": "async_close_cover_tilt",
    "stop_cover_tilt": "async_stop_cover_tilt",
    "set_cover_tilt_position": "async_set_cover_tilt_position",
}


class Covers:
    """Cover actions that record their calls (and optionally update the
    cover's state, like an optimistic cover would).

    The covers are plain states. Real cover entities (shade_control's paced
    covers) get their calls passed on instead, and targets (areas, floors,
    labels) are resolved as Home Assistant does.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.calls: list[Call] = []
        self.update_state = True
        for service in COVER_METHODS:
            hass.services.async_register("cover", service, self._handle)

    async def _handle(self, call: ServiceCall) -> None:
        selected = async_extract_referenced_entity_ids(
            self.hass, TargetSelection(call.data)
        )
        ids = sorted(
            e
            for e in selected.referenced | selected.indirectly_referenced
            if e.startswith("cover.")
        )
        data = {k: v for k, v in call.data.items() if k not in cv.ENTITY_SERVICE_FIELDS}
        component = self.hass.data[COVER_COMPONENT]
        for entity_id in ids:
            if (entity := component.get_entity(entity_id)) is not None:
                entity.async_set_context(call.context)
                await getattr(entity, COVER_METHODS[call.service])(**data)
                continue
            self.calls.append(
                Call(
                    call.service,
                    entity_id,
                    data,
                    asyncio.get_running_loop().time(),
                    call.context.id,
                )
            )
            if self.update_state:
                self._apply(entity_id, call)

    def _apply(self, entity_id: str, call: ServiceCall) -> None:
        state = self.hass.states.get(entity_id)
        if state is None:
            return
        attrs = dict(state.attributes)
        value = state.state
        match call.service:
            case "open_cover":
                value, attrs["current_position"] = "open", 100
            case "close_cover":
                value, attrs["current_position"] = "closed", 0
            case "set_cover_position":
                attrs["current_position"] = call.data["position"]
                value = "closed" if call.data["position"] == 0 else "open"
            case "set_cover_tilt_position":
                attrs["current_tilt_position"] = call.data["tilt_position"]
        self.hass.states.async_set(entity_id, value, attrs, context=call.context)

    def simple(self) -> list[tuple[str, str]]:
        """The calls as (service, entity id)."""
        return [(c.service, c.entity_id) for c in self.calls]

    def clear(self) -> None:
        self.calls.clear()


@pytest.fixture
async def covers(hass: HomeAssistant) -> Covers:
    """Cover actions that record their calls (set up after the cover
    integration, whose actions they replace)."""
    assert await async_setup_component(hass, "cover", {})
    return Covers(hass)


def add_cover(
    hass: HomeAssistant,
    entity_id: str,
    state: str = "open",
    features: int = FEATURES,
    device_class: str | None = "blind",
    **attrs: Any,
) -> None:
    """A cover state."""
    attributes = {"supported_features": features, "current_position": 100, **attrs}
    if device_class:
        attributes["device_class"] = device_class
    hass.states.async_set(entity_id, state, attributes)


def blind(cover: str, **data: Any) -> dict[str, Any]:
    """A blind's subentry data."""
    return {"cover": cover, "kind": "blind", **data}


async def wait_idle(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Wait until the send queue is empty and no tilt sequence is pending."""
    controller = entry.runtime_data
    # asyncio.sleep(0) only: freezegun stops the loop's clock in some tests
    for _ in range(5000):
        await hass.async_block_till_done()
        waiting = any(
            b._waiter is not None and not b._waiter.done()
            for b in controller.blinds.values()
        )
        if not controller.queue.pending and not controller.queue.busy and not waiting:
            await hass.async_block_till_done()
            return
        await asyncio.sleep(0)
    raise AssertionError("send queue didn't become idle")


type SetupFn = Callable[..., Coroutine[Any, Any, MockConfigEntry]]


@pytest.fixture
def setup(hass: HomeAssistant, hass_storage: dict[str, Any]) -> SetupFn:
    """Set up the controller with blinds: await setup(options, [blind...]).

    As an existing installation (its master switch stored on, a config
    entry of version 1.1, migrated), unless new_installation: then nothing
    is stored, the switch starts off and the entry is current."""

    async def _setup(
        options: dict[str, Any] | None = None,
        blinds: list[dict[str, Any]] | None = None,
        new_installation: bool = False,
    ) -> MockConfigEntry:
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Shade control",
            minor_version=2 if new_installation else 1,
            options={"command_gap": 0, **(options or {})},
            subentries_data=[
                ConfigSubentryData(
                    data=b,
                    subentry_type=SUBENTRY_BLIND,
                    title=b.get("title")
                    or b["cover"].split(".")[1].replace("_", " ").title(),
                    unique_id=b["cover"],
                )
                for b in blinds or []
            ],
        )
        entry.add_to_hass(hass)
        if not new_installation:
            key = f"{DOMAIN}.{entry.entry_id}"
            hass_storage[key] = {
                "version": controller_module.STORE_VERSION,
                "minor_version": 1,
                "key": key,
                "data": {"master": True, "blinds": {}},
            }
        assert await hass.config_entries.async_setup(entry.entry_id)
        await wait_idle(hass, entry)
        return entry

    return _setup


def blind_of(entry: MockConfigEntry, cover: str):
    """The runtime blind of a cover."""
    return next(b for b in entry.runtime_data.blinds.values() if b.cover == cover)


def _sections(result: Any) -> dict[str, Any]:
    schema = result.get("data_schema") if isinstance(result, dict) else None
    if schema is None:
        return {}
    return {
        str(marker): value
        for marker, value in schema.schema.items()
        if isinstance(value, section)
    }


def nest(result: Any, values: dict[str, Any]) -> dict[str, Any]:
    """A form's input given flat: each field put in its section."""
    sections = _sections(result)
    where = {
        str(field): name
        for name, value in sections.items()
        for field in value.schema.schema
    }
    out: dict[str, Any] = {name: {} for name in sections}
    for key, value in values.items():
        if key in where:
            out[where[key]][key] = value
        elif key in sections:
            out[key] = {**out[key], **value}
        else:
            out[key] = value
    return out


def form_fields(result: Any) -> dict[str, Any]:
    """A form's fields by name, those in sections included."""
    fields = {}
    for marker, value in result["data_schema"].schema.items():
        if isinstance(value, section):
            fields.update({str(m): m for m in value.schema.schema})
        else:
            fields[str(marker)] = marker
    return fields
