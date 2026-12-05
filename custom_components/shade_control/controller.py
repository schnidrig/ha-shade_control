"""The controller: house-wide state and the one send queue for all covers.

ShadeController owns the blinds (blind.py), the shading season, wind protection,
the master switch and the store that keeps modes, last commands and
overrides across restarts. It listens to every input entity and passes
changes on.

CommandQueue sends cover commands one after another, with a configurable
pause between them (some controllers lose commands that come too quickly). Before
sending it looks at everything pending: if every member of a configured
group cover needs the same open, close or stop, it sends one command to the
group instead. A tilt sequence (lift, then tilt once the cover stops moving)
is two commands; the second is queued when the first has finished.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COMMAND_GAP,
    CONF_GROUP_COVERS,
    CONF_RULES,
    CONF_SEASON_HYSTERESIS,
    CONF_SEASON_SENSOR,
    CONF_SEASON_THRESHOLD,
    CONF_WIND_HOLD,
    CONF_WIND_SENSORS,
    DOMAIN,
    SERVICE_TIMEOUT,
    SUBENTRY_BLIND,
    TICK_INTERVAL,
    TILT_SEQUENCE_TIMEOUT,
)
from .engine import ShadingSeason, WindProtection
from .rules import complete
from .schema import controller_options

if TYPE_CHECKING:
    from .blind import Blind

_LOGGER = logging.getLogger(__name__)

GROUPABLE = ("open_cover", "close_cover", "stop_cover")
MOVING = ("opening", "closing")
# Tilt sequence: time for the cover to start moving after the lift
# command, and how often to look whether it has stopped (patched in tests).
STILL_GRACE = 2.0
STILL_POLL = 1.0
STORE_VERSION = 1


def state_on(state: State | None) -> bool | None:
    """A binary state: True, False, or None (unknown, unavailable, missing)."""
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    return state.state == "on"


def state_float(state: State | None) -> float | None:
    """A numeric state, or None."""
    if state is None:
        return None
    try:
        return float(state.state)
    except ValueError:
        return None


def is_binary(entity_id: str | None) -> bool:
    """Whether an input entity is used as on/off rather than as a number."""
    return bool(entity_id) and entity_id.split(".")[0] in (
        "binary_sensor",
        "input_boolean",
        "switch",
    )


@dataclass
class Command:
    """One cover command for one blind.

    key: recorded as the blind's last command once sent (None for tilt and
    lift updates, which don't change it). expected: the end state, for
    telling our own cover changes from manual ones. then: the next step of
    a tilt sequence. seq: the blind's sequence number when it was made; a
    newer command cancels the rest of an older sequence.
    """

    blind: Blind
    service: str
    data: dict[str, Any] = field(default_factory=dict)
    key: list[Any] | None = None
    expected: str = "any"
    then: Command | None = None
    seq: int = 0
    no_group: bool = False  # the group failed: send it on its own

    @property
    def groupable(self) -> bool:
        """Whether a group cover can send it for several blinds."""
        return self.service in GROUPABLE and not self.data and not self.no_group


class CommandQueue:
    """Sends commands one after another, pausing between them."""

    def __init__(self, hass: HomeAssistant, controller: ShadeController) -> None:
        """Start empty; start() runs the worker."""
        self.hass = hass
        self.controller = controller
        self.pending: dict[str, Command] = {}  # by blind id, in order
        self._wakeup = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self.busy = False  # sending, or pausing before a command
        self._last_sent = float("-inf")  # loop time of the last command

    @property
    def gap(self) -> float:
        """The pause between commands, in seconds."""
        return float(self.controller.options[CONF_COMMAND_GAP])

    def start(self) -> None:
        """Run the worker in the background."""
        self._task = self.controller.entry.async_create_background_task(
            self.hass, self._worker(), f"{DOMAIN} send queue"
        )

    async def stop(self) -> None:
        """Stop the worker; pending commands are dropped."""
        self.pending.clear()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    def submit(self, command: Command) -> None:
        """Queue a command, replacing one still pending for the same blind."""
        self.pending.pop(command.blind.id, None)
        self.pending[command.blind.id] = command
        self._wakeup.set()

    def cancel(self, blind_id: str) -> None:
        """Drop a blind's pending command."""
        self.pending.pop(blind_id, None)

    async def _worker(self) -> None:
        while True:
            await self._wakeup.wait()
            self._wakeup.clear()
            self.busy = True
            loop = asyncio.get_running_loop()
            try:
                while self.pending:
                    # The pause holds between any two commands, also when
                    # the next one comes in a while after the last.
                    wait = self._last_sent + self.gap - loop.time()
                    if wait > 0:
                        await asyncio.sleep(wait)
                        continue
                    if await self._send_next():
                        self._last_sent = loop.time()
            finally:
                self.busy = False

    async def _send_next(self) -> bool:
        """Send the first pending command (or its group). True if sent."""
        first = next(iter(self.pending.values()))
        if group := self._group_for(first):
            entity_id, members = group
            for member in members:
                self.pending.pop(member.blind.id, None)
            context = Context()
            now = dt_util.utcnow()
            for member in members:
                member.blind.on_sending(member, context, now)
            if await self._call(entity_id, first.service, {}, context):
                now = dt_util.utcnow()
                for member in members:
                    member.blind.on_sent(member, context, now, via=entity_id)
                return True
            # The group failed: send the members one by one, first.
            for member in members:
                member.no_group = True
            rest = self.pending
            self.pending = {m.blind.id: m for m in members}
            self.pending.update(rest)
            return True
        self.pending.pop(first.blind.id, None)
        blind = first.blind
        if not blind.cover_available():
            blind.on_unavailable(first)
            return False
        context = Context()
        # Recorded before the call: the cover may change state during it.
        blind.on_sending(first, context, dt_util.utcnow())
        if await self._call(blind.cover, first.service, first.data, context):
            blind.on_sent(first, context, dt_util.utcnow())
            return True
        blind.on_unavailable(first)
        return True

    def _group_for(self, command: Command) -> tuple[str, list[Command]] | None:
        """The largest group cover that can send this command for all its
        members: each member is a blind with exactly this command pending."""
        if not command.groupable:
            return None
        by_cover = {c.blind.cover: c for c in self.pending.values()}
        candidates: list[tuple[str, list[str]]] = []
        for group_id in self.controller.options[CONF_GROUP_COVERS]:
            state = self.hass.states.get(group_id)
            # Assumed-state groups are often "unknown": only unavailable counts
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            members = state.attributes.get(ATTR_ENTITY_ID) or []
            if isinstance(members, str):
                members = [members]
            if command.blind.cover in members and len(members) > 1:
                candidates.append((group_id, list(members)))
        for group_id, members in sorted(candidates, key=lambda c: -len(c[1])):
            cmds = [by_cover.get(m) for m in members]
            if all(
                c is not None and c.groupable and c.service == command.service
                for c in cmds
            ):
                return group_id, [c for c in cmds if c is not None]
        return None

    async def _call(
        self, entity_id: str, service: str, data: dict[str, Any], context: Context
    ) -> bool:
        """Call one cover action. False if it failed."""
        _LOGGER.debug("cover.%s %s %s", service, entity_id, data or "")
        try:
            async with asyncio.timeout(SERVICE_TIMEOUT):
                await self.hass.services.async_call(
                    "cover",
                    service,
                    {ATTR_ENTITY_ID: entity_id, **data},
                    blocking=True,
                    context=context,
                )
        except (HomeAssistantError, TimeoutError) as err:
            _LOGGER.warning("cover.%s for %s failed: %s", service, entity_id, err)
            return False
        return True

    async def wait_until_still(self, entity_id: str) -> None:
        """Wait until a cover is no longer opening or closing (at most
        TILT_SEQUENCE_TIMEOUT)."""
        await asyncio.sleep(STILL_GRACE)
        loop = asyncio.get_running_loop()
        end = loop.time() + TILT_SEQUENCE_TIMEOUT
        while loop.time() < end:
            state = self.hass.states.get(entity_id)
            if state is None or state.state not in MOVING:
                return
            await asyncio.sleep(STILL_POLL)


class ShadeController:
    """The controller entry at runtime."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Read the settings; async_start() starts it."""
        self.hass = hass
        self.entry = entry
        self.options = controller_options(entry.options)
        self.rules = complete(self.options[CONF_RULES])
        self.season = ShadingSeason(
            float(self.options[CONF_SEASON_THRESHOLD]),
            float(self.options[CONF_SEASON_HYSTERESIS]),
        )
        self.wind = WindProtection(
            hold_time=timedelta(minutes=float(self.options[CONF_WIND_HOLD]))
        )
        self.master_on = True
        self.started = False  # Home Assistant has started: decisions run
        self.blinds: dict[str, Blind] = {}
        self.queue = CommandQueue(hass, self)
        self.device_id: str | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._unsubs: list[CALLBACK_TYPE] = []
        self._wind_timer: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []

    @property
    def season_sensor(self) -> str | None:
        """The shading season's input."""
        return self.options.get(CONF_SEASON_SENSOR)

    @property
    def wind_sensors(self) -> list[str]:
        """The house-wide wind sensors."""
        return list(self.options.get(CONF_WIND_SENSORS) or [])

    async def async_start(self) -> None:
        """Create the blinds, read the inputs, start listening and sending."""
        from .blind import Blind  # noqa: PLC0415 (blind.py imports this module)

        stored = await self._store.async_load() or {}
        self.master_on = stored.get("master", True)
        saved_blinds = stored.get("blinds", {})
        for subentry in self.entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_BLIND:
                continue
            blind = Blind(self, subentry, saved_blinds.get(subentry.subentry_id))
            await blind.async_setup()
            self.blinds[subentry.subentry_id] = blind
        self._update_season()
        self._update_wind(dt_util.utcnow())
        watched = {e for e in (self.season_sensor, *self.wind_sensors) if e}
        for blind in self.blinds.values():
            watched |= blind.watched
        if watched:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, sorted(watched), self._on_state
                )
            )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._on_tick, timedelta(seconds=TICK_INTERVAL)
            )
        )
        self.queue.start()
        # Decide only once Home Assistant has started: before that, inputs
        # (template sensors, helpers) may not exist yet, and acting on them
        # would move blinds back and forth at every restart.
        self._unsubs.append(async_at_started(self.hass, self._on_started))

    @callback
    def _on_started(self, hass: HomeAssistant) -> None:
        """Read the inputs again and decide for every blind."""
        self.started = True
        self._update_season()
        self._update_wind(dt_util.utcnow())
        self.notify()
        for blind in self.blinds.values():
            blind.refresh(immediate=True)

    async def async_stop(self) -> None:
        """Stop listening and sending; save the state."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._wind_timer:
            self._wind_timer()
            self._wind_timer = None
        for blind in self.blinds.values():
            blind.stop()
        await self.queue.stop()
        await self._store.async_save(self._data())

    def _data(self) -> dict[str, Any]:
        return {
            "master": self.master_on,
            "blinds": {i: b.as_dict() for i, b in self.blinds.items()},
        }

    @callback
    def save(self) -> None:
        """Save the state soon (modes, last commands, overrides, master)."""
        self._store.async_delay_save(self._data, 1)

    @callback
    def add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call update when the controller's state changes."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def notify(self) -> None:
        """Tell the controller's entities."""
        for update in list(self._listeners):
            update()

    @callback
    def _update_season(self) -> bool:
        """Read the season sensor. True if the season changed."""
        before = self.season.active
        sensor = self.season_sensor
        if sensor:
            state = self.hass.states.get(sensor)
            if is_binary(sensor):
                self.season.update_binary(state_on(state))
            else:
                self.season.update_numeric(state_float(state))
        return self.season.active != before

    @callback
    def _update_wind(self, now: datetime) -> tuple[bool, bool]:
        """Read the wind sensors. Returns (changed, cleared)."""
        before = self.wind.active
        self.wind.update(
            now, {e: state_on(self.hass.states.get(e)) for e in self.wind_sensors}
        )
        if self._wind_timer:
            self._wind_timer()
            self._wind_timer = None
        if self.wind.until is not None:
            self._wind_timer = async_track_point_in_utc_time(
                self.hass, self._on_wind_timer, self.wind.until
            )
        return self.wind.active != before, before and not self.wind.active

    @callback
    def _on_wind_timer(self, now: datetime) -> None:
        self._wind_timer = None
        self._wind_changed(now)

    @callback
    def _wind_changed(self, now: datetime) -> None:
        changed, cleared = self._update_wind(now)
        if changed:
            self.notify()
        # Wind clearing re-sends every blind's target (manual blinds hold).
        for blind in self.blinds.values():
            if changed or blind.wind is not None:
                blind.refresh(force=cleared, immediate=cleared)

    @callback
    def _on_state(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        now = dt_util.utcnow()
        if entity_id == self.season_sensor and self._update_season():
            self.notify()
            for blind in self.blinds.values():
                blind.refresh()
        if entity_id in self.wind_sensors:
            self._wind_changed(now)
        for blind in self.blinds.values():
            if entity_id in blind.watched:
                blind.on_state(event)

    @callback
    def _on_tick(self, now: datetime) -> None:
        """Once a minute, for time, sun and template conditions."""
        for blind in self.blinds.values():
            blind.refresh()

    @callback
    def set_master(self, on: bool) -> None:
        """The master switch. On re-sends every blind's target."""
        self.master_on = on
        self.save()
        self.notify()
        for blind in self.blinds.values():
            blind.refresh(force=on, immediate=on)

    @callback
    def resend_all(self) -> None:
        """Re-send every blind's target, ending all overrides."""
        for blind in self.blinds.values():
            blind.resend()
