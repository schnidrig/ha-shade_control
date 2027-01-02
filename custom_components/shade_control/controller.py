"""The controller: house-wide state and the one send queue for all covers.

ShadeController owns the blinds (blind.py), the shading and hot seasons,
wind and rain protection, the master switch and the store that keeps modes,
last commands and overrides across restarts. It listens to every input entity and passes
changes on.

CommandQueue sends cover commands one after another, with a configurable
gap between them (some controllers lose commands that come too quickly).
A tilt sequence (lift, then tilt once the cover stops moving)
is two commands; the second is queued when the first has finished.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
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
    CONF_HOT_HYSTERESIS,
    CONF_HOT_SENSOR,
    CONF_HOT_THRESHOLD,
    CONF_RAIN_HOLD,
    CONF_RAIN_SENSORS,
    CONF_RULES,
    CONF_SEASON_HYSTERESIS,
    CONF_SEASON_SENSOR,
    CONF_SEASON_THRESHOLD,
    CONF_WIND_HOLD,
    CONF_WIND_SENSORS,
    DOMAIN,
    KIND_AWNING,
    SEASON_AUTO,
    SEASONS,
    SERVICE_TIMEOUT,
    SUBENTRY_BLIND,
    TICK_INTERVAL,
    TILT_SEQUENCE_TIMEOUT,
)
from .engine import Protection, ShadingSeason
from .rules import complete
from .schema import controller_options

if TYPE_CHECKING:
    from .blind import Blind

_LOGGER = logging.getLogger(__name__)

MOVING = ("opening", "closing")
# Tilt sequence: time for the cover to start moving after the lift
# command, and how often to look whether it has stopped (patched in tests).
STILL_GRACE = 2.0
STILL_POLL = 1.0
# After the slats reach a reported tilt: for the motor to come to rest
SETTLE_PAUSE = 2.0
STORE_VERSION = 1
WIND = "wind"
RAIN = "rain"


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
    a tilt sequence, sent once the cover has stopped (with settle_tilt,
    also once it reports that tilt, and SETTLE_PAUSE later for the motor
    to come to rest). seq: the blind's sequence number when it was made; a
    newer command cancels the rest of an older sequence. manual: the cause
    (user, automation) of a paced cover's command; None for the rules'.
    entity: another cover of the blind (an awning's motorised valance):
    queued apart from the blind's own commands, not watched for hand moves.
    """

    blind: Blind
    service: str
    data: dict[str, Any] = field(default_factory=dict)
    key: list[Any] | None = None
    expected: str = "any"
    then: Command | None = None
    seq: int = 0
    manual: str | None = None
    settle_tilt: int | None = None  # then waits until the cover reports it
    entity: str | None = None  # another cover than the blind's

    @property
    def slot(self) -> str:
        """Its place in the queue: one per blind and cover."""
        return (
            self.blind.id if self.entity is None else f"{self.blind.id}|{self.entity}"
        )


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
        """The gap between commands, in seconds."""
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
        self.pending.pop(command.slot, None)
        self.pending[command.slot] = command
        self._wakeup.set()

    def cancel(self, blind_id: str) -> None:
        """Drop a blind's pending command."""
        self.pending.pop(blind_id, None)

    def send_now(self, command: Command) -> None:
        """Send a command at once, past the queue (a stop that waits behind
        other blinds' commands is no use). The next queued command still
        waits the gap after it."""
        self.pending.pop(command.slot, None)
        self._last_sent = asyncio.get_running_loop().time()
        self.controller.entry.async_create_background_task(
            self.hass, self._send(command), f"{DOMAIN} send now"
        )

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
        """Send the first pending command. True if sent."""
        first = next(iter(self.pending.values()))
        self.pending.pop(first.slot, None)
        return await self._send(first)

    async def _send(self, first: Command) -> bool:
        """Send one command. True if sent."""
        blind = first.blind
        if first.entity is not None:
            state = self.hass.states.get(first.entity)
            if state is None or state.state == STATE_UNAVAILABLE:
                return False
            await self._call(first.entity, first.service, first.data, Context())
            return True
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

    async def wait_until_tilt(self, entity_id: str, tilt: int) -> None:
        """Wait until a cover reports this tilt (at most
        TILT_SEQUENCE_TIMEOUT), then SETTLE_PAUSE."""
        loop = asyncio.get_running_loop()
        end = loop.time() + TILT_SEQUENCE_TIMEOUT
        while loop.time() < end:
            state = self.hass.states.get(entity_id)
            if state is None or state.attributes.get("current_tilt_position") == tilt:
                break
            await asyncio.sleep(STILL_POLL)
        await asyncio.sleep(SETTLE_PAUSE)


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
        self.hot = ShadingSeason(
            float(self.options[CONF_HOT_THRESHOLD]),
            float(self.options[CONF_HOT_HYSTERESIS]),
            active=False,
        )
        self.wind = Protection(
            hold_time=timedelta(minutes=float(self.options[CONF_WIND_HOLD]))
        )
        self.rain = Protection(
            hold_time=timedelta(minutes=float(self.options[CONF_RAIN_HOLD]))
        )
        self.master_on = True
        self.season_mode = SEASON_AUTO
        self.started = False  # Home Assistant has started: decisions run
        self.blinds: dict[str, Blind] = {}
        self.queue = CommandQueue(hass, self)
        self.device_id: str | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._unsubs: list[CALLBACK_TYPE] = []
        self._timers: dict[str, CALLBACK_TYPE] = {}  # protection hold times
        self._listeners: list[Callable[[], None]] = []

    @property
    def season_sensor(self) -> str | None:
        """The shading season's input."""
        return self.options.get(CONF_SEASON_SENSOR)

    @property
    def hot_sensor(self) -> str | None:
        """The hot season's input: its own sensor, else a numeric season
        sensor (a binary one says nothing about heat)."""
        if sensor := self.options.get(CONF_HOT_SENSOR):
            return sensor
        season = self.season_sensor
        return season if season and not is_binary(season) else None

    @property
    def wind_sensors(self) -> list[str]:
        """The house-wide wind sensors."""
        return list(self.options.get(CONF_WIND_SENSORS) or [])

    @property
    def rain_sensors(self) -> list[str]:
        """The house-wide rain sensors."""
        return list(self.options.get(CONF_RAIN_SENSORS) or [])

    def _protection(self, key: str) -> tuple[Protection, list[str]]:
        if key == WIND:
            return self.wind, self.wind_sensors
        return self.rain, self.rain_sensors

    async def async_start(self) -> None:
        """Create the blinds, read the inputs, start listening and sending."""
        from .blind import Blind  # noqa: PLC0415 (blind.py imports this module)

        stored = await self._store.async_load()
        # A new installation (nothing stored yet) starts with the master
        # switch off: the rules only show what they would do until someone
        # turns it on. An existing one keeps its state.
        self.master_on = False if stored is None else stored.get("master", True)
        stored = stored or {}
        self._apply_season_mode(stored.get("season", SEASON_AUTO))
        saved_blinds = stored.get("blinds", {})
        for subentry in self.entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_BLIND:
                continue
            blind = Blind(self, subentry, saved_blinds.get(subentry.subentry_id))
            await blind.async_setup()
            self.blinds[subentry.subentry_id] = blind
        # Awnings decide first: a blind behind one then sees its command
        # waiting and holds its lift until it has moved
        self.blinds = dict(
            sorted(self.blinds.items(), key=lambda item: item[1].kind != KIND_AWNING)
        )
        self._update_season()
        self._update_protection(WIND, dt_util.utcnow())
        self._update_protection(RAIN, dt_util.utcnow())
        watched = {
            e
            for e in (
                self.season_sensor,
                self.hot_sensor,
                *self.wind_sensors,
                *self.rain_sensors,
            )
            if e
        }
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
        self._update_protection(WIND, dt_util.utcnow())
        self._update_protection(RAIN, dt_util.utcnow())
        self.notify()
        for blind in self.blinds.values():
            blind.refresh(immediate=True)

    async def async_stop(self) -> None:
        """Stop listening and sending; save the state."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for timer in self._timers.values():
            timer()
        self._timers.clear()
        for blind in self.blinds.values():
            blind.stop()
        await self.queue.stop()
        await self._store.async_save(self._data())

    def _data(self) -> dict[str, Any]:
        return {
            "master": self.master_on,
            "season": self.season_mode,
            "blinds": {i: b.as_dict() for i, b in self.blinds.items()},
        }

    @callback
    def save(self) -> None:
        """Save the state soon (modes, last commands, overrides, master,
        season)."""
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
        """Read the shading and hot season sensors. True if either changed
        (also underneath a season set by hand)."""
        before = (self.season.automatic, self.hot.automatic)
        for season, sensor in (
            (self.season, self.season_sensor),
            (self.hot, self.hot_sensor),
        ):
            if sensor:
                state = self.hass.states.get(sensor)
                if is_binary(sensor):
                    season.update_binary(state_on(state))
                else:
                    season.update_numeric(state_float(state))
        return (self.season.automatic, self.hot.automatic) != before

    @callback
    def _apply_season_mode(self, mode: str) -> None:
        self.season_mode = mode if mode in SEASONS else SEASON_AUTO
        self.season.override, self.hot.override = SEASONS[self.season_mode]

    @callback
    def set_season_mode(self, mode: str) -> None:
        """The season select: both seasons as the sensors say, or set by
        hand. A change of season by hand skips the delays."""
        before = (self.season.active, self.hot.active)
        self._apply_season_mode(mode)
        self.save()
        self.notify()
        if (self.season.active, self.hot.active) != before:
            for blind in self.blinds.values():
                blind.refresh(immediate=True)

    @callback
    def _update_protection(self, key: str, now: datetime) -> tuple[bool, bool]:
        """Read the wind or rain sensors. Returns (changed, cleared): changed
        is any change of state, Active to Hold included."""
        protection, sensors = self._protection(key)
        before = protection.active
        state = protection.state
        protection.update(now, {e: state_on(self.hass.states.get(e)) for e in sensors})
        if timer := self._timers.pop(key, None):
            timer()
        if protection.until is not None:
            self._timers[key] = async_track_point_in_utc_time(
                self.hass, partial(self._on_protection_timer, key), protection.until
            )
        return protection.state != state, before and not protection.active

    @callback
    def _on_protection_timer(self, key: str, now: datetime) -> None:
        self._timers.pop(key, None)
        self._protection_changed(key, now)

    @callback
    def _protection_changed(self, key: str, now: datetime) -> None:
        changed, cleared = self._update_protection(key, now)
        if changed:
            self.notify()
        # Clearing re-sends the target of every blind it protected (manual
        # blinds hold).
        for blind in self.blinds.values():
            concerned = (
                changed or blind.wind is not None
                if key == WIND
                else changed and blind.rain_protect
            )
            if concerned:
                blind.refresh(force=cleared, immediate=cleared)

    @callback
    def _on_state(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        now = dt_util.utcnow()
        if entity_id in (self.season_sensor, self.hot_sensor) and self._update_season():
            self.notify()
            for blind in self.blinds.values():
                blind.refresh()
        if entity_id in self.wind_sensors:
            self._protection_changed(WIND, now)
        if entity_id in self.rain_sensors:
            self._protection_changed(RAIN, now)
        for blind in self.blinds.values():
            if entity_id in blind.watched:
                blind.on_state(event)

    @callback
    def _on_tick(self, now: datetime) -> None:
        """Once a minute, for time, sun and template conditions."""
        for blind in self.blinds.values():
            blind.refresh()

    def rule_inputs(self) -> dict[str, list[str]]:
        """Every entity the blinds' rows look at, with the names of those
        rows (each name once, in row order)."""
        found: dict[str, dict[str, None]] = {}
        for blind in self.blinds.values():
            for entity_id, rows in blind.rule_inputs.items():
                found.setdefault(entity_id, {}).update(dict.fromkeys(rows))
        return {entity_id: list(found[entity_id]) for entity_id in sorted(found)}

    @callback
    def set_master(self, on: bool) -> None:
        """The master switch. On ends every override (also one started by a
        hand move during the simulation) and re-sends every blind's target.
        Off, the default list's master row simulates the rows below it."""
        self.master_on = on
        self.save()
        self.notify()
        for blind in self.blinds.values():
            if on and blind.test is None:
                blind.override.end()
            blind.refresh(force=on, immediate=on)

    @callback
    def awning_changed(self, awning: Blind) -> None:
        """An awning started or stopped going in: the blinds behind it
        follow the open limit with or without it, at once."""
        covers = {awning.cover, awning.public_cover}
        for blind in self.blinds.values():
            if covers & set(blind.shaded_by):
                blind.follower.moved_at = None
                blind.refresh()

    @callback
    def resend_all(self) -> None:
        """Re-send every blind's target, ending all overrides."""
        for blind in self.blinds.values():
            blind.resend()
