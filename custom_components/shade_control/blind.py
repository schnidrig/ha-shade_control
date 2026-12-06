"""One blind at runtime: its rule list, mode, override and commands.

refresh() is the heart: it evaluates every rule's condition (blind conditions
and Home Assistant conditions), steps the rule machines (engine.py), picks the
target, and queues a command when the target changed, or when forced (a
mode set, a re-send, the master switch turned on, wind cleared). While a
blind stays in shade, the sun-following variants update only the tilt or
the lift.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, time, timedelta
import logging
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.components.cover import CoverEntityFeature
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import (
    ATTR_SUPPORTED_FEATURES,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    State,
    callback,
    split_entity_id,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import condition, config_validation as cv
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from .const import (
    ACTION_POSITION,
    ACTION_TILT,
    BC_OVERRIDE,
    CONF_COVER,
    CONF_EXTRA_WIND_SENSORS,
    CONF_IGNORE_SEASON,
    CONF_KIND,
    CONF_LIFT_CHANGE,
    CONF_LIFT_INTERVAL,
    CONF_MIN_ANGLE,
    CONF_OPEN_DELAY,
    CONF_OPEN_DELAY_ENABLE,
    CONF_OPEN_LIMIT_SENSOR,
    CONF_OVERRIDE_ENABLED,
    CONF_OVERRIDE_END,
    CONF_OVERRIDE_MINUTES,
    CONF_OVERRIDE_TIME,
    CONF_POSITION_GLASS_BOTTOM,
    CONF_POSITION_GLASS_TOP,
    CONF_PROFILE_SENSOR,
    CONF_RETILT_CHANGE,
    CONF_RETILT_INTERVAL,
    CONF_SHADE_DELAY,
    CONF_SHADE_DELAY_ENABLE,
    CONF_SHADE_SENSOR,
    CONF_SLAT_SPACING,
    CONF_SLAT_WIDTH,
    CONF_TILT_CALIBRATION,
    CONF_TILT_MARGIN,
    CONF_TRAVEL_TIME,
    KIND_AWNING,
    LIFT_OPEN_LIMIT,
    MODE_AUTO,
    MODE_MANUAL,
    MODES,
    RULE_BLIND_CONDITIONS,
    RULE_BLIND_DELAYS,
    RULE_CONDITIONS,
    RULE_ID,
    RULE_KEEP,
    RULE_KEEP_WHILE,
    RULE_MODES,
    RULE_NAME,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    TARGET_CLOSED,
    TARGET_HOLD,
    TARGET_MODE,
    TARGET_OPEN,
    TARGET_PROTECTED,
    TARGET_SHADE,
    TILT_BLOCK_SUN,
)
from .controller import Command, state_float, state_on
from .engine import (
    Decision,
    RuleInput,
    RuleMachine,
    WindProtection,
    decide,
    next_deadline,
)
from .override import CoverSnapshot, OverrideTracker, OwnCommand, cause_of, changed
from .rules import blind_rules
from .schema import ShadeAction, blind_settings, shade_action
from .shading import (
    LiftFollower,
    TiltResult,
    block_sun_tilt,
    open_limit_to_position,
    parse_calibration,
    should_retilt,
)

if TYPE_CHECKING:
    from .controller import ShadeController

_LOGGER = logging.getLogger(__name__)

type Checker = Callable[..., bool]


def kleene_and(values: Sequence[bool | None]) -> bool | None:
    """AND with unknown: False wins, then unknown, then True."""
    if any(v is False for v in values):
        return False
    if any(v is None for v in values):
        return None
    return True


def _minutes(value: Any) -> timedelta:
    return timedelta(minutes=float(value or 0))


def _snapshot(state: State) -> CoverSnapshot:
    return CoverSnapshot(
        state.state,
        state.attributes.get("current_position"),
        state.attributes.get("current_tilt_position"),
    )


class Blind:
    """A blind (or awning) and everything shade_control knows about it."""

    def __init__(
        self,
        controller: ShadeController,
        subentry: ConfigSubentry,
        stored: dict[str, Any] | None,
    ) -> None:
        """Read the settings and the saved state; async_setup() compiles."""
        self.controller = controller
        self.hass = controller.hass
        self.id = subentry.subentry_id
        self.name = subentry.title
        self.settings = blind_settings(controller.options, subentry.data)
        self.cover: str = self.settings[CONF_COVER]
        self.object_id = split_entity_id(self.cover)[1]
        self.kind: str = self.settings[CONF_KIND]
        self.rules = blind_rules(controller.rules, subentry.data)
        self.machines = [RuleMachine() for _ in self.rules]
        self._checkers: list[Checker | None] = [None] * len(self.rules)
        self._wait_checkers: list[Checker | None] = [None] * len(self.rules)
        self._keep_checkers: list[Checker | None] = [None] * len(self.rules)
        self.errors: list[str] = []
        stored = stored or {}
        self.mode: str = (
            stored.get("mode") if stored.get("mode") in MODES else MODE_AUTO
        )
        self.last_command: list[Any] | None = stored.get("last_command")
        self.last_command_at: datetime | None = (
            dt_util.parse_datetime(stored["last_command_at"])
            if stored.get("last_command_at")
            else None
        )
        self.override = OverrideTracker(
            travel_time=timedelta(seconds=float(self.settings[CONF_TRAVEL_TIME]))
        )
        self.override.restore(stored.get("override"))
        extra_wind = list(self.settings.get(CONF_EXTRA_WIND_SENSORS) or [])
        self.wind_sensors = [*controller.wind_sensors, *extra_wind]
        self.wind: WindProtection | None = (
            WindProtection(hold_time=controller.wind.hold_time) if extra_wind else None
        )
        self.decision = Decision(TARGET_HOLD, None, None)
        self.without_override = self.decision
        self.conds: list[bool | None] = [False] * len(self.rules)
        self.target: str = TARGET_HOLD
        self.reason = ""
        self.pending_key: list[Any] | None = None
        self.catch_up = False
        self.seq = 0
        self.tilt_sent: int | None = None
        self.tilt_at: datetime | None = None
        self.tilt_info: TiltResult | None = None
        self.profile_angle: float | None = None
        self.follower = LiftFollower(
            min_change=float(self.settings[CONF_LIFT_CHANGE]),
            min_interval=_minutes(self.settings[CONF_LIFT_INTERVAL]),
        )
        self.watched: set[str] = set()
        self._timer: CALLBACK_TYPE | None = None
        self._waiter: asyncio.Task[None] | None = None
        self._listeners: list[Callable[[], None]] = []

    # --- setup -----------------------------------------------------------

    async def async_setup(self) -> None:
        """Compile the rules' conditions and collect the entities to watch."""
        watched = {self.cover, *self.wind_sensors}
        for key in (
            CONF_SHADE_SENSOR,
            CONF_SHADE_DELAY_ENABLE,
            CONF_OPEN_DELAY_ENABLE,
            CONF_PROFILE_SENSOR,
            CONF_OPEN_LIMIT_SENSOR,
        ):
            if entity_id := self.settings.get(key):
                watched.add(entity_id)
        for i, rule in enumerate(self.rules):
            label = f"{self.name}: {rule.get(RULE_NAME) or rule[RULE_ID]}"
            self._checkers[i] = await self._compile(
                rule.get(RULE_CONDITIONS), label, watched
            )
            self._wait_checkers[i] = await self._compile(
                rule.get(RULE_WAIT_WHILE), f"{label} (wait only while)", watched
            )
            self._keep_checkers[i] = await self._compile(
                rule.get(RULE_KEEP_WHILE), f"{label} (keep only while)", watched
            )
        self.watched = watched

    async def _compile(
        self,
        conditions: list[Any] | None,
        label: str,
        watched: set[str],
        log: bool = True,
    ) -> Checker | None:
        """A checker for some conditions (ANDed); None if there are none.

        Invalid conditions never match (and are logged, unless log is off).
        """
        if not conditions:
            return None
        try:
            # Syntax first (it turns "05:30" into a time), as automations do
            validated = await condition.async_validate_conditions_config(
                self.hass, cv.CONDITIONS_SCHEMA(conditions)
            )
            checker = await condition.async_conditions_from_config(
                self.hass, validated, _LOGGER, label
            )
        except (HomeAssistantError, vol.Invalid) as err:
            if log:
                _LOGGER.error("Invalid condition in %s: %s", label, err)
                self.errors.append(f"{label}: {err}")
            return lambda *_: False
        for config in validated:
            watched |= condition.async_extract_entities(config)
        return checker

    @callback
    def stop(self) -> None:
        """Cancel timers and tasks."""
        if self._timer:
            self._timer()
            self._timer = None
        if self._waiter:
            self._waiter.cancel()
            self._waiter = None

    def as_dict(self) -> dict[str, Any]:
        """What survives a restart."""
        return {
            "mode": self.mode,
            "last_command": self.last_command,
            "last_command_at": self.last_command_at.isoformat()
            if self.last_command_at
            else None,
            "override": self.override.as_dict(),
        }

    @callback
    def add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call update when the blind's state changes."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    # --- inputs ----------------------------------------------------------

    def _on(self, key: str, unknown: bool | None) -> bool | None:
        """A binary input of this blind (None if not configured: unknown)."""
        entity_id = self.settings.get(key)
        if not entity_id:
            return None
        value = state_on(self.hass.states.get(entity_id))
        return unknown if value is None else value

    def shade_input(self) -> bool | None:
        """The shade sensor: on, off, or None (unknown: hold). Without a
        shade sensor the sun rule never applies."""
        if not self.settings.get(CONF_SHADE_SENSOR):
            return False
        return self._on(CONF_SHADE_SENSOR, None)

    def season_input(self) -> bool:
        """The shading season."""
        return self.controller.season.active

    def hot_input(self) -> bool:
        """The hot season."""
        return self.controller.hot.active

    def wind_active(self) -> bool:
        """Wind protection for this blind (its own copy with extra sensors)."""
        return (self.wind or self.controller.wind).active

    def _blind_condition(self, name: str) -> bool | None:
        match name:
            case "shade":
                return self.shade_input()
            case "not_shade":
                shade = self.shade_input()
                return None if shade is None else not shade
            # Ignore shading season: rows don't need the season for this
            # blind. Outside the season is still the real season.
            case "season":
                return self.settings.get(CONF_IGNORE_SEASON) or self.season_input()
            case "not_season":
                return not self.season_input()
            case "hot":
                return self.hot_input()
            case "not_hot":
                return not self.hot_input()
            case "wind":
                return self.wind_active()
            case "not_wind":
                return not self.wind_active()
            case "override":
                return self.override.active
            case "master_on":
                return self.controller.master_on
            case "master_off":
                return not self.controller.master_on
        return False  # pragma: no cover

    def _check(self, checker: Checker | None) -> bool:
        if checker is None:
            return True
        try:
            return bool(checker(None))
        except HomeAssistantError as err:
            _LOGGER.debug("%s: condition failed: %s", self.name, err)
            return False

    def _conditions(
        self,
        rules: list[dict[str, Any]] | None = None,
        checkers: list[Checker | None] | None = None,
    ) -> list[bool | None]:
        results: list[bool | None] = []
        if rules is None or checkers is None:
            rules, checkers = self.rules, self._checkers
        for rule, checker in zip(rules, checkers, strict=True):
            values = [
                self._blind_condition(s) for s in rule.get(RULE_BLIND_CONDITIONS, [])
            ]
            if modes := rule.get(RULE_MODES):
                values.append(self.mode in modes)
            if checker is not None:
                values.append(self._check(checker))
            results.append(kleene_and(values))
        return results

    def _input(self, i: int, cond: bool | None) -> RuleInput:
        rule = self.rules[i]
        if rule.get(RULE_BLIND_DELAYS):
            return RuleInput(
                cond,
                wait=_minutes(self.settings[CONF_SHADE_DELAY]),
                wait_enabled=self._on(CONF_SHADE_DELAY_ENABLE, True) is not False,
                keep=_minutes(self.settings[CONF_OPEN_DELAY]),
                keep_enabled=self._on(CONF_OPEN_DELAY_ENABLE, True) is not False,
            )
        return RuleInput(
            cond,
            wait=_minutes(rule.get(RULE_WAIT)),
            wait_enabled=self._check(self._wait_checkers[i]),
            keep=_minutes(rule.get(RULE_KEEP)),
            keep_enabled=self._check(self._keep_checkers[i]),
        )

    def cover_state(self) -> State | None:
        """The cover's current state."""
        return self.hass.states.get(self.cover)

    def cover_available(self) -> bool:
        """Whether the cover can take a command."""
        state = self.cover_state()
        return state is not None and state.state != STATE_UNAVAILABLE

    def _supports(self, feature: CoverEntityFeature) -> bool:
        state = self.cover_state()
        if state is None:
            return True  # can't tell yet; the action will say
        return bool(int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0)) & feature)

    # --- decisions -------------------------------------------------------

    @callback
    def refresh(self, *, force: bool = False, immediate: bool = False) -> None:
        """Evaluate the rules and send what's needed."""
        if not self.controller.started:
            return
        now = dt_util.utcnow()
        if self.wind is not None:
            self.wind.update(
                now, {e: state_on(self.hass.states.get(e)) for e in self.wind_sensors}
            )
        for _ in range(2):
            self.conds = self._conditions()
            for i, (machine, cond) in enumerate(
                zip(self.machines, self.conds, strict=True)
            ):
                machine.update(now, self._input(i, cond), immediate)
            self.decision = decide(self.rules, self.machines, self.conds)
            self.without_override = decide(
                self.rules,
                self.machines,
                self.conds,
                skip=lambda r: BC_OVERRIDE in r.get(RULE_BLIND_CONDITIONS, []),
            )
            if self.override.due(now, self._resolve(self.without_override.target)):
                _LOGGER.debug("%s: manual override ended", self.name)
                self.override.end()
                force = True
                continue
            break
        target = self._resolve(self.decision.target)
        self.target = target
        self._act(target, self.decision.rule, force, now)
        self._schedule(now)
        self.controller.save()
        self._notify()

    async def async_preview(
        self,
        controller_rules: Sequence[Mapping[str, Any]],
        differences: Mapping[str, Any] | None = None,
    ) -> tuple[Decision, str]:
        """Which rule would win with the current states if the controller's
        list were `controller_rules` (the options flow's unsaved list) and the
        blind's rule differences `differences` (the blind form's unsaved ones),
        and the target. Waits and keeps aren't counted; nothing is sent."""
        rules = blind_rules(
            controller_rules,
            self.settings if differences is None else differences,
        )
        checkers = [
            await self._compile(rule.get(RULE_CONDITIONS), "", set(), log=False)
            for rule in rules
        ]
        conds = self._conditions(rules, checkers)
        machines = [RuleMachine() for _ in rules]
        now = dt_util.utcnow()
        for machine, cond in zip(machines, conds, strict=True):
            machine.update(now, RuleInput(cond), immediate=True)
        decision = decide(rules, machines, conds)
        return decision, self._resolve(decision.target)

    def _resolve(self, target: str) -> str:
        """A row with target "mode" asks for the mode."""
        return self.mode if target == TARGET_MODE else target

    def _act(
        self, target: str, rule: dict[str, Any] | None, force: bool, now: datetime
    ) -> None:
        if target == TARGET_HOLD:
            name = (rule.get(RULE_NAME) or rule[RULE_ID]) if rule else "no rule"
            self.reason = f"hold ({name}): no command"
            return
        if not self.controller.master_on and target != TARGET_PROTECTED:
            self.reason = "master switch off: no command"
            return
        action = (
            shade_action(self.settings, rule.get("shade_action") if rule else None)
            if target == TARGET_SHADE
            else None
        )
        key: list[Any] = [target, *action.key] if action else [target]
        if not self.cover_available():
            self.catch_up = True
            self.reason = "cover unavailable: sent when it's back"
            return
        known = self.pending_key if self.pending_key is not None else self.last_command
        if not force and key == known:
            self.reason = "unchanged"
            if action is not None and self.pending_key is None:
                self._follow_sun(action, now)
            return
        self.reason = "sent" if force is False else "re-sent"
        self._send(target, action, key, now)

    def _send(
        self, target: str, action: ShadeAction | None, key: list[Any], now: datetime
    ) -> None:
        self.seq += 1
        self.catch_up = False
        if self._waiter:
            self._waiter.cancel()
            self._waiter = None
        command = self._command_for(target, action, key, now)
        self.pending_key = key
        self.controller.queue.submit(command)

    def _command_for(
        self, target: str, action: ShadeAction | None, key: list[Any], now: datetime
    ) -> Command:
        awning = self.kind == KIND_AWNING
        if target in (TARGET_OPEN, TARGET_PROTECTED, TARGET_CLOSED) or action is None:
            if awning:
                return self._cmd("close_cover", key, "closed")
            if target == TARGET_CLOSED:
                return self._cmd("close_cover", key, "closed")
            return self._cmd("open_cover", key, "open")
        if awning:
            match action.action:
                case "open":
                    return self._cmd("open_cover", key, "open")
                case "position":
                    return self._position(action.position, key)
            return self._cmd("stop_cover", key, "any")
        match action.action:
            case "close":
                return self._cmd("close_cover", key, "closed")
            case "position":
                return self._position(self._lift(action, now), key)
            case "tilt":
                lift = self._lift(action, now)
                tilt = self._tilt(action, now)
                if lift >= 100:
                    first = self._cmd("open_cover", key, "open")
                elif lift <= 0:
                    first = self._cmd("close_cover", key, "closed")
                else:
                    first = self._position(lift, key)
                if lift < 100 and self._supports(CoverEntityFeature.SET_TILT_POSITION):
                    first.then = self._tilt_cmd(tilt, now)
                return first
        return self._cmd("stop_cover", key, "any")

    def _cmd(self, service: str, key: list[Any] | None, expected: str) -> Command:
        return Command(self, service, key=key, expected=expected, seq=self.seq)

    def _position(self, position: int, key: list[Any] | None) -> Command:
        if not self._supports(CoverEntityFeature.SET_POSITION):
            _LOGGER.warning("%s can't take a position; closing instead", self.cover)
            return self._cmd("close_cover", key, "closed")
        return Command(
            self,
            "set_cover_position",
            {"position": position},
            key=key,
            expected="position",
            seq=self.seq,
        )

    def _tilt_cmd(self, tilt: int, now: datetime) -> Command:
        self.tilt_sent, self.tilt_at = tilt, now
        return Command(
            self,
            "set_cover_tilt_position",
            {"tilt_position": tilt},
            expected="tilt",
            seq=self.seq,
        )

    def _open_limit_position(self) -> int | None:
        value = state_float(
            self.hass.states.get(self.settings.get(CONF_OPEN_LIMIT_SENSOR) or "")
        )
        if value is None:
            return None
        return open_limit_to_position(
            value,
            self.settings.get(CONF_POSITION_GLASS_TOP),
            self.settings.get(CONF_POSITION_GLASS_BOTTOM),
        )

    def _lift(self, action: ShadeAction, now: datetime) -> int:
        """The lift for a new shade command (fixed, or from the open limit)."""
        if action.lift_mode == LIFT_OPEN_LIMIT:
            wanted = self._open_limit_position()
            if wanted is not None:
                self.follower.position, self.follower.moved_at = wanted, now
                self.follower.pending = False
                return wanted
        self.follower.position, self.follower.moved_at = action.position, now
        return action.position

    def _block_sun(self) -> TiltResult | None:
        self.profile_angle = state_float(
            self.hass.states.get(self.settings.get(CONF_PROFILE_SENSOR) or "")
        )
        if self.profile_angle is None:
            return None
        min_angle = self.settings.get(CONF_MIN_ANGLE)
        self.tilt_info = block_sun_tilt(
            self.profile_angle,
            float(self.settings[CONF_SLAT_WIDTH]),
            float(self.settings[CONF_SLAT_SPACING]),
            parse_calibration(self.settings[CONF_TILT_CALIBRATION]),
            float(self.settings[CONF_TILT_MARGIN]),
            None if min_angle in (None, "") else float(min_angle),
        )
        return self.tilt_info

    def _tilt(self, action: ShadeAction, now: datetime) -> int:
        """The tilt for a new shade command (fixed, or blocking the sun)."""
        if action.tilt_mode == TILT_BLOCK_SUN and (result := self._block_sun()):
            return result.tilt
        if action.tilt_mode == TILT_BLOCK_SUN and self.tilt_sent is not None:
            return self.tilt_sent  # profile angle unknown: keep the tilt
        return action.tilt

    def _follow_sun(self, action: ShadeAction, now: datetime) -> None:
        """While the blind stays in shade: lift and tilt updates."""
        if (
            action.action not in (ACTION_POSITION, ACTION_TILT)
            or self.kind == KIND_AWNING
        ):
            return
        if action.lift_mode == LIFT_OPEN_LIMIT:
            position = self.follower.update(now, self._open_limit_position())
            if position is not None:
                self.seq += 1
                first = self._position(position, None)
                if (
                    action.action == ACTION_TILT
                    and position < 100
                    and self._supports(CoverEntityFeature.SET_TILT_POSITION)
                ):
                    # Moving the lift resets the slats.
                    first.then = self._tilt_cmd(self._tilt(action, now), now)
                self.controller.queue.submit(first)
                return
        if (
            action.action == ACTION_TILT
            and action.tilt_mode == TILT_BLOCK_SUN
            and self.follower.position != 100
            and self._supports(CoverEntityFeature.SET_TILT_POSITION)
            and (result := self._block_sun()) is not None
            and should_retilt(
                self.tilt_sent,
                result.tilt,
                self.tilt_at,
                now,
                float(self.settings[CONF_RETILT_CHANGE]),
                _minutes(self.settings[CONF_RETILT_INTERVAL]),
            )
        ):
            self.seq += 1
            self.controller.queue.submit(self._tilt_cmd(result.tilt, now))

    # --- queue callbacks -------------------------------------------------

    @callback
    def on_sending(self, command: Command, context: Context, now: datetime) -> None:
        """A command is about to go out: remember its context, so the cover
        changes it causes aren't taken for manual moves."""
        self.override.record(
            OwnCommand(
                context.id,
                now,
                command.expected,
                position=command.data.get("position"),
                tilt=command.data.get("tilt_position"),
            )
        )

    @callback
    def on_sent(self, command: Command, context: Context, now: datetime) -> None:
        """A command went out."""
        if command.key is not None:
            self.last_command, self.last_command_at = command.key, now
            if self.pending_key == command.key:
                self.pending_key = None
        if command.then is not None and command.seq == self.seq:
            then = command.then
            self._waiter = self.controller.entry.async_create_background_task(
                self.hass, self._after_still(then), f"{self.cover} tilt sequence"
            )
        self.controller.save()
        self._notify()

    async def _after_still(self, then: Command) -> None:
        await self.controller.queue.wait_until_still(self.cover)
        if then.seq == self.seq:
            self.controller.queue.submit(then)

    @callback
    def on_unavailable(self, command: Command) -> None:
        """The cover couldn't take a command: send the target when it's back."""
        _LOGGER.info(
            "%s is unavailable; %s is sent when it's back", self.cover, command.service
        )
        if command.key is not None and self.pending_key == command.key:
            self.pending_key = None
        self.catch_up = True
        self.reason = "cover unavailable: sent when it's back"
        self._notify()

    # --- events ----------------------------------------------------------

    @callback
    def on_state(self, event: Event[EventStateChangedData]) -> None:
        """An input changed (the controller filters for watched entities)."""
        if event.data["entity_id"] == self.cover:
            self._on_cover(event)
            return
        self.refresh()

    def _on_cover(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if new is None or new.state == STATE_UNAVAILABLE:
            self._notify()
            return
        if old is None or old.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            # Back (or first state): doesn't count as a manual move.
            if self.catch_up:
                self.refresh(force=True)
            return
        before, after = _snapshot(old), _snapshot(new)
        if not changed(before, after):
            return
        now = dt_util.utcnow()
        context = new.context
        if (
            not self.settings[CONF_OVERRIDE_ENABLED]
            or self.override.active
            or self.mode == MODE_MANUAL
            or self.target == TARGET_PROTECTED
            or not self.controller.master_on
            or self.override.is_own(
                context.id, context.parent_id, now, before, after, context.user_id
            )
        ):
            return
        cause = cause_of(context.user_id, context.parent_id)
        _LOGGER.debug("%s moved by %s: manual override", self.cover, cause)
        self.override.start(
            now,
            self._resolve(self.without_override.target),
            cause,
            self.settings[CONF_OVERRIDE_END],
            float(self.settings[CONF_OVERRIDE_MINUTES]),
            _parse_time(self.settings[CONF_OVERRIDE_TIME]),
            dt_util.now(),
        )
        self.controller.queue.cancel(self.id)
        self.pending_key = None
        self.seq += 1
        self.refresh()

    # --- user actions ----------------------------------------------------

    @callback
    def set_mode(self, mode: str) -> None:
        """Set the mode: always re-sends, even the same mode, and ends an
        override."""
        self.mode = mode
        self.override.end()
        self.refresh(force=True, immediate=True)

    @callback
    def resend(self) -> None:
        """Re-send the current target, ending an override."""
        self.override.end()
        self.refresh(force=True, immediate=True)

    @callback
    def reset_override(self) -> None:
        """End an override without re-sending anything else."""
        if self.override.active:
            self.override.end()
            self.refresh(force=True)

    # --- timers and entities ---------------------------------------------

    def _schedule(self, now: datetime) -> None:
        times = [
            t
            for t in (
                next_deadline(self.machines),
                self.override.until if self.override.active else None,
                self.follower.next_check(),
                self.wind.until if self.wind else None,
            )
            if t is not None
        ]
        if self._timer:
            self._timer()
            self._timer = None
        if times:
            when = max(min(times), now + timedelta(milliseconds=10))
            self._timer = async_track_point_in_utc_time(self.hass, self._on_timer, when)

    @callback
    def _on_timer(self, now: datetime) -> None:
        self._timer = None
        self.refresh()

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    def pending_until(self) -> datetime | None:
        """When the next wait or keep ends."""
        return next_deadline(self.machines)

    def trace(self) -> list[str]:
        """Each rule's state, for the target sensor."""
        return [
            f"{i + 1}. {rule.get(RULE_NAME) or rule[RULE_ID]}: {machine.describe(cond)}"
            for i, (rule, machine, cond) in enumerate(
                zip(self.rules, self.machines, self.conds, strict=True)
            )
        ]


def _parse_time(value: Any) -> time:
    if isinstance(value, time):
        return value
    parsed = dt_util.parse_time(str(value))
    return parsed or time(7, 0)
