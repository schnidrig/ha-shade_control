"""One blind at runtime: its rule list, mode, override and commands.

refresh() is the heart: it evaluates every rule's condition (blind conditions
and Home Assistant conditions), steps the rule machines (engine.py), picks the
target, and queues a command when the target changed, or when forced (a
mode set, a re-send, the master switch turned on, wind or rain cleared).
While a blind stays in shade, the sun-following variants update only the
tilt or the lift.

A test (testing.py) sets some inputs by hand: the input readers below
return the test's value where it sets one. simulate() works out what the
blind would do without touching it; start_test() runs the blind itself on
the test inputs until stop_test().
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
import copy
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
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
)
from homeassistant.util import dt as dt_util

from .const import (
    ACTION_FOLLOW_EXTENSION,
    ACTION_POSITION,
    ACTION_TILT,
    BC_COVER_NOT_OPEN,
    BC_COVER_OPEN,
    BC_OVERRIDE,
    BLIND_CONDITIONS,
    CONF_COVER,
    CONF_DRY_AFTER_RAIN,
    CONF_EXTENSION_SENSOR,
    CONF_EXTRA_WIND_SENSORS,
    CONF_FURTHEST_OUT,
    CONF_HIGHEST_POSITION,
    CONF_HIGHEST_PROTECT,
    CONF_HIGHEST_WHILE,
    CONF_IGNORE_SEASON,
    CONF_KIND,
    CONF_LEAST_OUT,
    CONF_LIFT_CHANGE,
    CONF_LIFT_INTERVAL,
    CONF_LOWEST_POSITION,
    CONF_LOWEST_WHILE,
    CONF_MIN_ANGLE,
    CONF_OCCUPANCY_SENSORS,
    CONF_OPEN_DELAY,
    CONF_OPEN_DELAY_ENABLE,
    CONF_OPEN_LIMIT_AWNING_SENSOR,
    CONF_OPEN_LIMIT_SENSOR,
    CONF_OVERRIDE_ENABLED,
    CONF_OVERRIDE_END,
    CONF_OVERRIDE_MIN_MOVE,
    CONF_OVERRIDE_MIN_TILT,
    CONF_OVERRIDE_MINUTES,
    CONF_OVERRIDE_TIME,
    CONF_POSITION_GLASS_BOTTOM,
    CONF_POSITION_GLASS_TOP,
    CONF_PROFILE_SENSOR,
    CONF_RAIN_PROTECT,
    CONF_RETILT_CHANGE,
    CONF_RETILT_INTERVAL,
    CONF_SHADE_DELAY,
    CONF_SHADE_DELAY_ENABLE,
    CONF_SHADED_BY,
    CONF_SLAT_SPACING,
    CONF_SLAT_WIDTH,
    CONF_STRATEGY_ROWS,
    CONF_SUN_SENSOR,
    CONF_TILT_CALIBRATION,
    CONF_TILT_MARGIN,
    CONF_TILT_REHOME,
    CONF_TILT_STEPS,
    CONF_TRAVEL_TIME,
    CONF_VALANCE_COVER,
    CONF_VALANCE_SENSOR,
    CONF_WINDOW_SENSORS,
    DEFAULT_TILT_REHOME,
    END_TARGET_CHANGE,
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
    RULE_KEEP_UNTIL_RAISED,
    RULE_KEEP_WHILE,
    RULE_MODES,
    RULE_NAME,
    RULE_TARGET,
    RULE_WAIT,
    RULE_WAIT_WHILE,
    STRATEGY_AUTO,
    STRATEGY_AWNINGS_FIRST,
    STRATEGY_BY_HAND,
    STRATEGY_CHOICES,
    STRATEGY_CONDITIONS,
    STRATEGY_RANK,
    TARGET_CLOSED,
    TARGET_HOLD,
    TARGET_MODE,
    TARGET_OPEN,
    TARGET_PROTECTED,
    TARGET_SHADE,
    TARGET_SIMULATION,
    TILT_BLOCK_SUN,
)
from .controller import Command, state_float, state_on
from .engine import (
    Decision,
    Protection,
    RuleInput,
    RuleMachine,
    decide,
    next_deadline,
)
from .override import (
    CAUSE_AUTOMATION,
    CAUSE_USER,
    MOVE_BELOW_MINIMUM,
    MOVE_DURING_HOLD,
    MOVE_HOLD_ENDED,
    MOVE_IGNORED,
    MOVE_MODE_MANUAL,
    MOVE_OVERRIDE_ON,
    MOVE_OVERRIDE_STARTED,
    MOVE_PROTECTED,
    MOVE_QUIET,
    MOVE_TEST,
    CoverSnapshot,
    HandMove,
    MoveRecorder,
    OverrideTracker,
    OwnCommand,
    cause_of,
    changed,
    raised,
)
from .rules import blind_rules, strategy_rows
from .schema import ShadeAction, blind_settings, shade_action
from .shading import (
    LiftFollower,
    TiltResult,
    block_sun_tilt,
    open_limit_to_position,
    parse_calibration,
    should_retilt,
    step_up,
    tilt_to_step,
)
from .testing import (
    IN_HIGHEST_WHILE,
    IN_HOT,
    IN_LOWEST_WHILE,
    IN_MASTER,
    IN_MODE,
    IN_OCCUPIED,
    IN_OPEN_LIMIT,
    IN_OVERRIDE,
    IN_PROFILE_ANGLE,
    IN_RAIN,
    IN_SEASON,
    IN_SUN,
    IN_WIND,
    IN_WINDOW,
    TEST_TIMEOUT,
    TestInputs,
    TestResult,
    describe_command,
)
from .wrapper import public_id

if TYPE_CHECKING:
    from .controller import ShadeController

_LOGGER = logging.getLogger(__name__)

type Checker = Callable[..., bool]

# The settings that name one input entity of a blind
ENTITY_SETTINGS = (
    CONF_SUN_SENSOR,
    CONF_SHADE_DELAY_ENABLE,
    CONF_OPEN_DELAY_ENABLE,
    CONF_PROFILE_SENSOR,
    CONF_OPEN_LIMIT_SENSOR,
    CONF_LOWEST_WHILE,
    CONF_HIGHEST_WHILE,
    CONF_EXTENSION_SENSOR,
    CONF_OPEN_LIMIT_AWNING_SENSOR,
    CONF_VALANCE_SENSOR,
)
# A cover that is moving
MOVING_STATES = ("opening", "closing")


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
        # Entity IDs follow the ID people know the cover by (wrapper.py)
        self.object_id = split_entity_id(
            public_id(controller.entry, self.id, self.cover)
        )[1]
        # The ID people know the cover by (a hidden original's old one)
        self.public_cover = f"cover.{self.object_id}"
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
        # Moved by someone else during a hold since the last command: it's
        # no longer where that command left it, so the next target is sent
        # even if it's the same
        self.moved_in_hold: bool = bool(stored.get("moved_in_hold"))
        self.override = OverrideTracker(
            travel_time=timedelta(seconds=float(self.settings[CONF_TRAVEL_TIME])),
            min_move=int(self.settings[CONF_OVERRIDE_MIN_MOVE]),
            min_tilt=int(self.settings[CONF_OVERRIDE_MIN_TILT]),
        )
        self.override.restore(stored.get("override"))
        # Hand moves: the one going on and the last one (for the dashboard)
        self.moves = MoveRecorder(last=stored.get("last_move"))
        latches = stored.get("latches") or {}
        for rule, machine in zip(self.rules, self.machines, strict=True):
            if rule.get(RULE_KEEP_UNTIL_RAISED) and rule[RULE_ID] in latches:
                until = latches[rule[RULE_ID]]
                machine.restore_latch(dt_util.parse_datetime(until) if until else None)
        # Rows with the cover's own state as a blind condition: evaluated
        # again on every cover change
        self.cover_rows = any(
            {BC_COVER_OPEN, BC_COVER_NOT_OPEN} & set(r.get(RULE_BLIND_CONDITIONS, []))
            for r in self.rules
        )
        extra_wind = list(self.settings.get(CONF_EXTRA_WIND_SENSORS) or [])
        self.wind_sensors = [*controller.wind_sensors, *extra_wind]
        self.wind: Protection | None = (
            Protection(hold_time=controller.wind.hold_time) if extra_wind else None
        )
        self.window_sensors = list(self.settings.get(CONF_WINDOW_SENSORS) or [])
        self.occupancy_sensors = list(self.settings.get(CONF_OCCUPANCY_SENSORS) or [])
        self.decision = Decision(TARGET_HOLD, None, None)
        self.without_override = self.decision
        self.conds: list[bool | None] = [False] * len(self.rules)
        self.target: str = TARGET_HOLD
        self.reason = ""
        self.pending_key: list[Any] | None = None
        # While a "simulation" row applies: what would have been sent last
        # (so "would send" follows the change-only rule), and whether the
        # last decision was simulated
        self.sim_last_command: list[Any] | None = None
        self.simulating = False
        self.catch_up = False
        self.seq = 0
        self.tilt_sent: int | None = None
        self.tilt_at: datetime | None = None
        self.tilt_info: TiltResult | None = None
        self.profile_angle: float | None = None
        # Slats in steps: tilts sent since they were last at an end
        self.step_tilts = 0
        self.follower = LiftFollower(
            min_change=float(self.settings[CONF_LIFT_CHANGE]),
            min_interval=_minutes(self.settings[CONF_LIFT_INTERVAL]),
            safe_up=self.kind == KIND_AWNING,
        )
        # Awnings (docs/awnings.md): the strategy chosen (auto or one of
        # them), the one that applies, and the strategy row that chose it
        self.strategy_choice: str = (
            stored.get("strategy")
            if stored.get("strategy") in STRATEGY_CHOICES
            else STRATEGY_AUTO
        )
        own_rows = self.settings.get(CONF_STRATEGY_ROWS)
        self.strategy_rows = strategy_rows(
            own_rows
            if own_rows is not None
            else controller.options.get(CONF_STRATEGY_ROWS)
        )
        self._strategy_checkers: list[Checker | None] = []
        self.strategy: str = STRATEGY_AWNINGS_FIRST
        self.strategy_row: str | None = None
        self.valance_cover: str | None = self.settings.get(CONF_VALANCE_COVER)
        self.valance_sent: int | None = None
        # Blinds behind awnings: the awnings' covers, and whether one of
        # them was moving (or had a command waiting) at the last refresh
        self.shaded_by: list[str] = list(self.settings.get(CONF_SHADED_BY) or [])
        self.awning_busy = False
        # Dry after rain: taken in wet by rain protection, and once dry and
        # calm out until drying_until
        self.wet: bool = bool(stored.get("wet"))
        self.drying_until: datetime | None = (
            dt_util.parse_datetime(stored["drying_until"])
            if stored.get("drying_until")
            else None
        )
        self.watched: set[str] = set()
        # The entities each row looks at: entity → row names, in row order
        self.rule_inputs: dict[str, list[str]] = {}
        self._timer: CALLBACK_TYPE | None = None
        self._waiter: asyncio.Task[None] | None = None
        # Ends the hand move going on, once no manual change came for a while
        self._move_timer: CALLBACK_TYPE | None = None
        self.move_quiet = MOVE_QUIET
        self._listeners: list[Callable[[], None]] = []
        # Test mode: the inputs of an executed test (never stored)
        self.test: TestInputs | None = None
        self.test_until: datetime | None = None
        self._test_timer: CALLBACK_TYPE | None = None
        self.submitted: Command | None = None  # the last command queued
        # The limits at the last refresh (lowest, highest)
        self._limits_seen: tuple[int | None, int | None] = (None, None)

    # --- setup -----------------------------------------------------------

    async def async_setup(self) -> None:
        """Compile the rules' conditions and collect the entities to watch."""
        watched = {
            self.cover,
            *self.wind_sensors,
            *self.window_sensors,
            *self.occupancy_sensors,
            *self.shaded_by,
        }
        if self.kind == KIND_AWNING:
            for i, row in enumerate(self.strategy_rows):
                label = f"{self.name}: strategy row {i + 1}"
                self._strategy_checkers.append(
                    await self._compile(row.get(RULE_CONDITIONS), label, watched)
                )
                watched |= self._blind_condition_entities(
                    row.get(RULE_BLIND_CONDITIONS, [])
                )
        for key in ENTITY_SETTINGS:
            if entity_id := self.settings.get(key):
                watched.add(entity_id)
        for i, rule in enumerate(self.rules):
            label = f"{self.name}: {rule.get(RULE_NAME) or rule[RULE_ID]}"
            unknown = [
                c
                for c in rule.get(RULE_BLIND_CONDITIONS, [])
                if c not in BLIND_CONDITIONS
            ]
            if unknown:
                _LOGGER.warning(
                    "Unknown blind condition %s in %s: the row never applies",
                    ", ".join(unknown),
                    label,
                )
                self.errors.append(
                    f"{label}: unknown blind condition {', '.join(unknown)}"
                )
            row_watched: set[str] = set()
            self._checkers[i] = await self._compile(
                rule.get(RULE_CONDITIONS), label, row_watched
            )
            self._wait_checkers[i] = await self._compile(
                rule.get(RULE_WAIT_WHILE), f"{label} (wait only while)", row_watched
            )
            self._keep_checkers[i] = await self._compile(
                rule.get(RULE_KEEP_WHILE), f"{label} (keep only while)", row_watched
            )
            watched |= row_watched
            # Listed, not watched: the blind conditions' entities are
            # watched as the blind's or the controller's inputs
            row_inputs = row_watched | self._blind_condition_entities(
                rule.get(RULE_BLIND_CONDITIONS, [])
            )
            row_name = rule.get(RULE_NAME) or rule[RULE_ID]
            for entity_id in sorted(row_inputs):
                self.rule_inputs.setdefault(entity_id, []).append(row_name)
        self.watched = watched
        if not self.settings[CONF_OVERRIDE_ENABLED] and any(
            r.get(RULE_KEEP_UNTIL_RAISED) for r in self.rules
        ):
            _LOGGER.warning(
                "%s: manual moves are ignored, so a row kept until raised by hand"
                " ends only by its keep time or 'keep only while'",
                self.name,
            )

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

    def _blind_condition_entities(self, names: Sequence[str]) -> set[str]:
        """The entities behind a row's blind conditions (the override, the
        master switch and the cover's own state aren't entities to show)."""
        controller = self.controller
        found: set[str] = set()
        for name in names:
            match name:
                case "sun" | "not_sun":
                    entities = [self.settings.get(CONF_SUN_SENSOR)]
                case "season" if self.settings.get(CONF_IGNORE_SEASON):
                    entities = []  # true without the season
                case "season" | "not_season":
                    entities = [controller.season_sensor]
                case "hot" | "not_hot":
                    entities = [controller.hot_sensor]
                case "wind" | "not_wind":
                    entities = self.wind_sensors
                case "rain" | "not_rain":
                    entities = controller.rain_sensors if self.rain_protect else []
                case "window_open" | "window_closed":
                    entities = self.window_sensors
                case "occupied" | "not_occupied":
                    entities = self.occupancy_sensors
                case _:
                    entities = []
            found.update(e for e in entities if e)
        return found

    @callback
    def stop(self) -> None:
        """Cancel timers and tasks."""
        self._cancel_move_timer()
        if self._timer:
            self._timer()
            self._timer = None
        if self._waiter:
            self._waiter.cancel()
            self._waiter = None
        if self._test_timer:
            self._test_timer()
            self._test_timer = None
        self.test = None

    def as_dict(self) -> dict[str, Any]:
        """What survives a restart."""
        return {
            "mode": self.mode,
            "strategy": self.strategy_choice,
            "wet": self.wet,
            "drying_until": self.drying_until.isoformat()
            if self.drying_until
            else None,
            "last_command": self.last_command,
            "last_command_at": self.last_command_at.isoformat()
            if self.last_command_at
            else None,
            "moved_in_hold": self.moved_in_hold,
            "override": self.override.as_dict(),
            "last_move": self.moves.last,
            "latches": {
                rule[RULE_ID]: machine.until.isoformat() if machine.until else None
                for rule, machine in zip(self.rules, self.machines, strict=True)
                if machine.latched
            },
        }

    @callback
    def add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call update when the blind's state changes."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    # --- inputs ----------------------------------------------------------

    def _on(self, key: str, unknown: bool | None) -> bool | None:
        """A binary input of this blind (None if not configured: unknown)."""
        if self.test is not None and self.test.has(key):
            return self.test.get(key)
        entity_id = self.settings.get(key)
        if not entity_id:
            return None
        value = state_on(self.hass.states.get(entity_id))
        return unknown if value is None else value

    def sun_input(self) -> bool | None:
        """The sun sensor: on, off, or None (unknown: hold). Without a
        sun sensor the sun rule never applies."""
        if self.test is not None and self.test.has(IN_SUN):
            return self.test.get(IN_SUN)
        if not self.settings.get(CONF_SUN_SENSOR):
            return False
        return self._on(CONF_SUN_SENSOR, None)

    def season_input(self) -> bool:
        """The shading season."""
        if self.test is not None and self.test.has(IN_SEASON):
            return self.test.get(IN_SEASON)
        return self.controller.season.active

    def hot_input(self) -> bool:
        """The hot season."""
        if self.test is not None and self.test.has(IN_HOT):
            return self.test.get(IN_HOT)
        return self.controller.hot.active

    def wind_active(self) -> bool:
        """Wind protection for this blind (its own copy with extra sensors).

        In an executed test real wind always counts: a test can switch
        protection on, but not off."""
        real = (self.wind or self.controller.wind).active
        if self.test is None or not self.test.has(IN_WIND):
            return real
        if self.test.execute:
            return real or self.test.get(IN_WIND)
        return self.test.get(IN_WIND)

    @property
    def rain_protect(self) -> bool:
        """Whether rain protection applies to this blind (by default: to
        awnings only)."""
        value = self.settings.get(CONF_RAIN_PROTECT)
        return self.kind == KIND_AWNING if value is None else bool(value)

    def rain_active(self) -> bool:
        """Rain protection, as the house has it (whether or not it applies
        to this blind). As for wind, an executed test can switch it on but
        not off."""
        real = self.controller.rain.active
        if self.test is None or not self.test.has(IN_RAIN):
            return real
        if self.test.execute:
            return real or self.test.get(IN_RAIN)
        return self.test.get(IN_RAIN)

    def _readings(self, sensors: list[str]) -> list[bool | None]:
        return [state_on(self.hass.states.get(e)) for e in sensors]

    def window_input(self) -> bool | None:
        """The window: open while any of its sensors is on, unknown while
        none is on and one is unknown. Without sensors it counts as closed."""
        if self.test is not None and self.test.has(IN_WINDOW):
            return self.test.get(IN_WINDOW)
        readings = self._readings(self.window_sensors)
        if any(readings):
            return True
        return None if None in readings else False

    def occupied_input(self) -> bool:
        """Occupied while any sensor is on or unknown (the cautious side):
        the blind's own (its room's), else the controller's (the house's).
        Without sensors it counts as occupied."""
        if self.test is not None and self.test.has(IN_OCCUPIED):
            return self.test.get(IN_OCCUPIED)
        if not self.occupancy_sensors:
            return True
        return any(r is not False for r in self._readings(self.occupancy_sensors))

    def _limit(self, key: str, while_key: str) -> int | None:
        """A position limit as it applies now, or None (no limit).

        Blinds only. With an "only while" entity the limit applies while it
        is on or unknown (the cautious side)."""
        value = self.settings.get(key)
        if self.kind == KIND_AWNING or value in (None, ""):
            return None
        has_while = self.settings.get(while_key) or (
            self.test is not None and self.test.has(while_key)
        )
        if has_while and self._on(while_key, True) is False:
            return None
        return int(value)

    def lowest_position(self) -> int | None:
        """The lowest position the blind may go to now, or None."""
        return self._limit(CONF_LOWEST_POSITION, CONF_LOWEST_WHILE)

    def highest_position(self, target: str | None = None) -> int | None:
        """The highest position the blind may go to now, or None. While
        protected (target), only if the limit is set to apply then too."""
        if target == TARGET_PROTECTED and not self.settings.get(CONF_HIGHEST_PROTECT):
            return None
        return self._limit(CONF_HIGHEST_POSITION, CONF_HIGHEST_WHILE)

    def _within(self, position: int, target: str | None = None) -> int:
        """A position within the limits (the lowest wins if they cross)."""
        if (highest := self.highest_position(target)) is not None:
            position = min(position, highest)
        if (lowest := self.lowest_position()) is not None:
            position = max(position, lowest)
        return position

    def _limited(
        self, target: str, action: ShadeAction | None
    ) -> tuple[int | None, int | None]:
        """The limits (lowest, highest) that can change the command for a
        target; None for one that can't."""
        lowest, highest = self.lowest_position(), self.highest_position(target)
        if target == TARGET_CLOSED:
            return lowest, None
        if target in (TARGET_OPEN, TARGET_PROTECTED):
            return None, highest
        if target != TARGET_SHADE or action is None:
            return None, None
        if action.action in (ACTION_POSITION, ACTION_TILT):
            follows = action.lift_mode == LIFT_OPEN_LIMIT
            return (
                lowest
                if lowest is not None and (follows or action.position < lowest)
                else None,
                highest
                if highest is not None and (follows or action.position > highest)
                else None,
            )
        return lowest, None  # close, favourite (its position is unknown)

    def master_on(self) -> bool:
        """The master switch, for this blind."""
        if self.test is not None and self.test.has(IN_MASTER):
            return self.test.get(IN_MASTER)
        return self.controller.master_on

    def override_active(self) -> bool:
        """Whether this blind's manual override is on."""
        if self.test is not None and self.test.has(IN_OVERRIDE):
            return self.test.get(IN_OVERRIDE)
        return self.override.active

    @property
    def effective_mode(self) -> str:
        """The mode the rules see (a test's mode, else the blind's)."""
        if self.test is not None and self.test.has(IN_MODE):
            return self.test.get(IN_MODE)
        return self.mode

    def _blind_condition(self, name: str) -> bool | None:
        match name:
            case "sun":
                return self.sun_input()
            case "not_sun":
                sun = self.sun_input()
                return None if sun is None else not sun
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
            # Rain protection on: only for blinds it applies to.
            case "rain":
                return self.rain_protect and self.rain_active()
            case "not_rain":
                return not (self.rain_protect and self.rain_active())
            case "window_open":
                return self.window_input()
            case "window_closed":
                window = self.window_input()
                return None if window is None else not window
            case "occupied":
                return self.occupied_input()
            case "not_occupied":
                return not self.occupied_input()
            case "override":
                return self.override_active()
            case "master_on":
                return self.master_on()
            case "master_off":
                return not self.master_on()
            case "cover_open":
                return self.cover_open()
            case "cover_not_open":
                cover_open = self.cover_open()
                return None if cover_open is None else not cover_open
        if name == "drying":
            return self.drying()
        if name == "not_drying":
            return not self.drying()
        if name == "is_awning":
            return self.kind == KIND_AWNING
        if name == "is_blind":
            return self.kind != KIND_AWNING
        if name in STRATEGY_CONDITIONS:
            # Awnings only: a blind follows its awnings' strategy by its
            # open limit, not by rows
            return (
                self.kind == KIND_AWNING
                and self.strategy == (STRATEGY_CONDITIONS[name])
            )
        return False  # pragma: no cover

    def cover_open(self) -> bool | None:
        """Whether the cover is fully open: position 100 %, or without a
        position the state open. Moving: not open. Unknown: None."""
        state = self.cover_state()
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        if state.state in ("opening", "closing"):
            return False
        position = state.attributes.get("current_position")
        if position is not None:
            return position >= 100
        return state.state == "open"

    # --- awnings (docs/awnings.md) ----------------------------------------

    def update_strategy(self) -> bool:
        """An awning's strategy: the one chosen, or with Auto the first
        strategy row that applies (none: awnings first). An unknown row
        doesn't apply. True if it changed."""
        before = self.strategy
        if self.kind != KIND_AWNING:
            return False
        if self.strategy_choice != STRATEGY_AUTO:
            self.strategy, self.strategy_row = self.strategy_choice, None
            return self.strategy != before
        self.strategy, self.strategy_row = STRATEGY_AWNINGS_FIRST, None
        for row, checker in zip(
            self.strategy_rows, self._strategy_checkers, strict=False
        ):
            values = [
                self._blind_condition(c) for c in row.get(RULE_BLIND_CONDITIONS, [])
            ]
            if checker is not None:
                values.append(self._check(checker))
            if kleene_and(values) is True:
                self.strategy = row[RULE_TARGET]
                self.strategy_row = row.get(RULE_NAME) or row[RULE_ID]
                break
        return self.strategy != before

    @callback
    def set_strategy(self, choice: str) -> None:
        """Choose an awning's strategy (auto: the strategy rows). Like a
        mode, choosing re-sends, even the same one; the blinds behind it
        follow at once."""
        if self.kind != KIND_AWNING or choice not in STRATEGY_CHOICES:
            return
        self.strategy_choice = choice
        self.update_strategy()
        self.refresh(force=True, immediate=True)
        self.controller.awning_changed(self)

    def drying(self) -> bool:
        """Whether the awning is out to dry after rain now."""
        return self.drying_until is not None and dt_util.utcnow() < self.drying_until

    def _update_drying(self, now: datetime) -> None:
        """Dry after rain (awnings with the setting): rain protection taking
        the awning in while it's out leaves it wet. Once rain protection has
        ended (its hold time: dry for a while) and there is no wind, it goes
        out for the minutes set; rain again starts over."""
        minutes = self.settings.get(CONF_DRY_AFTER_RAIN)
        if self.kind != KIND_AWNING or not minutes:
            self.wet, self.drying_until = False, None
            return
        if self.rain_protect and self.rain_active():
            state = self.cover_state()
            if not self.wet and state is not None and self.cover_available():
                # Out (not fully in) when the rain came
                position = state.attributes.get("current_position")
                self.wet = (
                    position > 0 if position is not None else state.state != "closed"
                )
            self.drying_until = None
            return
        if not self.wet:
            return
        if self.drying_until is None:
            if not self.wind_active():
                self.drying_until = now + timedelta(minutes=float(minutes))
        elif now >= self.drying_until:
            self.wet, self.drying_until = False, None

    def _awnings(self) -> list[Blind]:
        """The awnings of this controller the blind is shaded by."""
        by_cover = {}
        for blind in self.controller.blinds.values():
            by_cover[blind.cover] = by_cover[blind.public_cover] = blind
        return [
            b
            for c in self.shaded_by
            if (b := by_cover.get(c)) is not None and b.kind == KIND_AWNING
        ]

    def blind_strategy(self) -> str | None:
        """The strategy of a blind behind awnings: its awnings' (an awning
        that isn't this controller's is moved by hand); of several, the
        one that shades more. None: no awning in front."""
        if self.kind == KIND_AWNING or not (
            self.shaded_by or self.settings.get(CONF_OPEN_LIMIT_AWNING_SENSOR)
        ):
            return None
        managed = {}
        for awning in self._awnings():
            managed[awning.cover] = managed[awning.public_cover] = awning.strategy
        found = {managed.get(c, STRATEGY_BY_HAND) for c in self.shaded_by}
        for strategy in STRATEGY_RANK:
            if strategy in found:
                return strategy
        return STRATEGY_BY_HAND if found else STRATEGY_AWNINGS_FIRST

    def _uses_awning_limit(self) -> bool:
        """Whether the blind follows the open limit with its awnings."""
        return self.blind_strategy() in (STRATEGY_AWNINGS_FIRST, STRATEGY_BY_HAND)

    def _awnings_busy(self) -> bool:
        """Whether an awning in front is moving or has a command waiting:
        the blind then holds its lift until it has stopped."""
        if not self._uses_awning_limit():
            return False
        queued = self.controller.queue.pending
        for cover in self.shaded_by:
            state = self.hass.states.get(cover)
            if state is not None and state.state in MOVING_STATES:
                return True
        return any(b.id in queued for b in self._awnings())

    def _extension_position(self) -> int | None:
        """An awning's position from its extension sensor: rounded up
        (further out), within its limits. None: unknown."""
        value = state_float(
            self.hass.states.get(self.settings.get(CONF_EXTENSION_SENSOR) or "")
        )
        if value is None:
            return None
        return self._awning_within(step_up(value, int(self.settings[CONF_LIFT_CHANGE])))

    def _awning_within(self, position: int) -> int:
        """An awning's shade position within its limits: not further out
        than *furthest out*, not less than *least out* (a position 0, in,
        stays in). The furthest wins if they cross."""
        least = self.settings.get(CONF_LEAST_OUT)
        if least not in (None, "") and position > 0:
            position = max(position, int(least))
        furthest = self.settings.get(CONF_FURTHEST_OUT)
        if furthest not in (None, ""):
            position = min(position, int(furthest))
        return position

    def _valance(self, target: str, action: ShadeAction | None) -> None:
        """A motorised valance: follows its sensor (% down) while the
        awning follows the extension; up for everything else (before the
        awning comes in: it's queued first)."""
        if not self.valance_cover:
            return
        position = 100
        if (
            target == TARGET_SHADE
            and action is not None
            and action.action == ACTION_FOLLOW_EXTENSION
        ):
            down = state_float(
                self.hass.states.get(self.settings.get(CONF_VALANCE_SENSOR) or "")
            )
            if down is None:
                return  # unknown: as it is
            step = int(self.settings[CONF_LIFT_CHANGE])
            position = 100 - step_up(down, step)
            if (
                self.valance_sent is not None
                and self.valance_sent < position < 100
                and position - self.valance_sent < step
            ):
                return  # up (less shade) only by the minimum change
        if position == self.valance_sent:
            return
        self.valance_sent = position
        command = Command(
            self,
            "set_cover_position",
            {"position": position},
            expected="any",
            seq=self.seq,
            entity=self.valance_cover,
        )
        self.controller.queue.submit(command)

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
                values.append(self.effective_mode in modes)
            if checker is not None:
                values.append(self._check(checker))
            if self.test is not None and rule.get(RULE_ID) in self.test.rows:
                results.append(self.test.rows[rule[RULE_ID]])
                continue
            results.append(kleene_and(values))
        return results

    def _input(self, i: int, cond: bool | None) -> RuleInput:
        rule = self.rules[i]
        # A fully open blind can't be raised: no latch starts, and one ends
        latch = bool(rule.get(RULE_KEEP_UNTIL_RAISED)) and self.cover_open() is not True
        if rule.get(RULE_BLIND_DELAYS):
            return RuleInput(
                cond,
                wait=_minutes(self.settings[CONF_SHADE_DELAY]),
                wait_enabled=self._on(CONF_SHADE_DELAY_ENABLE, True) is not False,
                keep=_minutes(self.settings[CONF_OPEN_DELAY]),
                keep_enabled=self._on(CONF_OPEN_DELAY_ENABLE, True) is not False,
                latch=latch,
            )
        return RuleInput(
            cond,
            wait=_minutes(rule.get(RULE_WAIT)),
            wait_enabled=self._check(self._wait_checkers[i]),
            keep=_minutes(rule.get(RULE_KEEP)),
            keep_enabled=self._check(self._keep_checkers[i]),
            latch=latch,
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
    def refresh(
        self, *, force: bool = False, immediate: bool = False, send: bool = True
    ) -> None:
        """Evaluate the rules and send what's needed. send=False: send
        nothing now and count the target as sent (the blind is taken as it
        is)."""
        if not self.controller.started:
            return
        if self.test is not None and self.test.skip_delays:
            immediate = True
        now = dt_util.utcnow()
        if self.wind is not None:
            self.wind.update(
                now, {e: state_on(self.hass.states.get(e)) for e in self.wind_sensors}
            )
        self._update_drying(now)
        if self.update_strategy():
            self.controller.awning_changed(self)
        busy = self._awnings_busy()
        if self.awning_busy and not busy:
            # The awning has stopped: follow where it is now, at once
            self.follower.moved_at = None
        self.awning_busy = busy
        sim_ended = False
        for _ in range(3):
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
            # The simulation ended: every target is sent again, and an
            # override from a hand move during it ends (as with a re-send)
            if self.simulating and not self._sim_applies() and not sim_ended:
                sim_ended = True
                force = True
                self.sim_last_command = None
                if self.test is None and self.override.active:
                    _LOGGER.debug("%s: simulation ended, override ended", self.name)
                    self.override.end()
                    continue
            # A test's targets don't end a real override.
            if self.test is None and self.override.due(
                now, self._resolve(self.without_override.target)
            ):
                _LOGGER.debug("%s: manual override ended", self.name)
                self.override.end()
                force = True
                continue
            break
        self.simulating = self._sim_applies()
        target = self._resolve(self.decision.target)
        self.target = target
        self._act(target, self.decision.rule, force, now, send)
        limits = (self.lowest_position(), self.highest_position(target))
        if limits != self._limits_seen:
            self._keep_within_limits()
        self._limits_seen = limits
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

    def _sim_applies(self) -> bool:
        """Whether a "simulation" row applies (or is unknown), whichever row
        wins: a protection row above it doesn't end the simulation."""
        return any(
            rule[RULE_TARGET] == TARGET_SIMULATION and (machine.winning or cond is None)
            for rule, machine, cond in zip(
                self.rules, self.machines, self.conds, strict=True
            )
        )

    def _resolve(self, target: str) -> str:
        """A row with target "mode" asks for the mode."""
        return self.effective_mode if target == TARGET_MODE else target

    def _plan(
        self,
        target: str,
        rule: dict[str, Any] | None,
        force: bool,
        simulation: tuple[int, dict[str, Any]] | None = None,
    ) -> tuple[str, str, ShadeAction | None, list[Any] | None]:
        """What to do for a target, without doing it: (step, reason, shade
        action, command key). step: none, unavailable, unchanged, send or
        simulated (would be sent, but a "simulation" row applies)."""
        sim = ""
        if simulation is not None:
            index, sim_rule = simulation
            name = sim_rule.get(RULE_NAME) or sim_rule[RULE_ID]
            sim = f" (simulation: {index + 1}. {name})"
        if target == TARGET_HOLD:
            name = (rule.get(RULE_NAME) or rule[RULE_ID]) if rule else "no rule"
            return "none", f"hold ({name}): no command{sim}", None, None
        action = (
            shade_action(self.settings, rule.get("shade_action") if rule else None)
            if target == TARGET_SHADE
            else None
        )
        key: list[Any] = [target, *action.key] if action else [target]
        limit = ""
        lowest, highest = self._limited(target, action)
        if lowest is not None:
            key.append(f"lowest {lowest}")
            limit += f" (not below the lowest position, {lowest} %)"
        if highest is not None:
            key.append(f"highest {highest}")
            limit += f" (not above the highest position, {highest} %)"
        if simulation is not None:
            if not force and key == self.sim_last_command:
                return "none", "unchanged" + limit + sim, action, key
            return "simulated", "would be sent" + limit + sim, action, key
        if not self.cover_available():
            return "unavailable", "cover unavailable: sent when it's back", action, key
        known = self.pending_key if self.pending_key is not None else self.last_command
        if self.pending_key is None and self.moved_in_hold:
            known = None
        if not force and key == known:
            return "unchanged", "unchanged" + limit, action, key
        return "send", ("sent" if force is False else "re-sent") + limit, action, key

    def _act(
        self,
        target: str,
        rule: dict[str, Any] | None,
        force: bool,
        now: datetime,
        send: bool = True,
    ) -> None:
        step, self.reason, action, key = self._plan(
            target, rule, force, self.decision.simulation
        )
        if not send and step in ("send", "unavailable", "simulated"):
            # Taken as it is: later commands compare with this target
            self.last_command = key
            self.moved_in_hold = False
            if step == "simulated":
                self.sim_last_command = key
            self.catch_up = False
            self.reason = "mode set without sending: blind taken as it is"
            return
        if (
            self.awning_busy
            and step == "send"
            and action is not None
            and action.lift_mode == LIFT_OPEN_LIMIT
        ):
            # Decided again once the awning in front has stopped
            self.reason = "waiting for the awning in front to stop"
            return
        match step:
            case "unavailable":
                self.catch_up = True
            case "unchanged":
                if action is not None and self.pending_key is None:
                    if self.kind == KIND_AWNING:
                        self._valance(target, action)
                    if not self.awning_busy:
                        self._follow_sun(action, now)
            case "send":
                assert key is not None
                self._send(target, action, key, now)
            case "simulated":
                _LOGGER.debug("%s would send %s: %s", self.name, key, self.reason)
                self.sim_last_command = key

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
        extends = target == TARGET_SHADE
        if self.kind == KIND_AWNING and not extends:
            self._valance(target, action)  # up first, then in
        self._submit(command)
        if self.kind == KIND_AWNING and extends:
            self._valance(target, action)

    def _submit(self, command: Command) -> None:
        self.submitted = command
        self.controller.queue.submit(command)

    def _dry_command(
        self, target: str, action: ShadeAction | None, key: list[Any], now: datetime
    ) -> Command:
        """The command _command_for would make, leaving the blind as it was
        (it records the lift and tilt it sends)."""
        saved = (
            copy.copy(self.follower),
            self.tilt_sent,
            self.tilt_at,
            self.tilt_info,
            self.profile_angle,
        )
        try:
            return self._command_for(target, action, key, now)
        finally:
            (
                self.follower,
                self.tilt_sent,
                self.tilt_at,
                self.tilt_info,
                self.profile_angle,
            ) = saved

    def _command_for(
        self, target: str, action: ShadeAction | None, key: list[Any], now: datetime
    ) -> Command:
        awning = self.kind == KIND_AWNING
        lowest = self.lowest_position()
        if target in (TARGET_OPEN, TARGET_PROTECTED, TARGET_CLOSED) or action is None:
            if awning:
                return self._cmd("close_cover", key, "closed")
            if target == TARGET_CLOSED:
                if lowest is not None:
                    return self._position(lowest, key)
                return self._cmd("close_cover", key, "closed")
            if self.highest_position(target) is not None:
                return self._position(self._within(100, target), key)
            return self._cmd("open_cover", key, "open")
        if awning:
            match action.action:
                case "open":
                    if self.settings.get(CONF_FURTHEST_OUT) not in (None, ""):
                        return self._position(self._awning_within(100), key)
                    return self._cmd("open_cover", key, "open")
                case "position":
                    return self._position(self._awning_within(action.position), key)
                case "follow_extension":
                    wanted = self._extension_position()
                    if wanted is None:  # unknown: the fixed position
                        wanted = self._awning_within(action.position)
                    self.follower.position, self.follower.moved_at = wanted, now
                    self.follower.pending = False
                    return self._position(wanted, key)
            return self._cmd("stop_cover", key, "any")
        if lowest is not None and action.action not in ("position", "tilt"):
            # Close, and a favourite position nobody can check: the limit
            return self._position(lowest, key)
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
            if self.lowest_position() is not None:
                # Never close a blind that has a lowest position (a highest
                # one alone closes, which stays below it)
                _LOGGER.warning(
                    "%s can't take a position; opening instead (lowest position)",
                    self.cover,
                )
                return self._cmd("open_cover", key, "open")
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
        if self.test is not None and self.test.has(IN_OPEN_LIMIT):
            value: float | None = self.test.get(IN_OPEN_LIMIT)
        else:
            value = None
            if self._uses_awning_limit():
                # Unknown: the open limit without the awning (safe side)
                value = state_float(
                    self.hass.states.get(
                        self.settings.get(CONF_OPEN_LIMIT_AWNING_SENSOR) or ""
                    )
                )
            if value is None:
                value = state_float(
                    self.hass.states.get(
                        self.settings.get(CONF_OPEN_LIMIT_SENSOR) or ""
                    )
                )
        if value is None:
            return None
        return self._within(
            open_limit_to_position(
                value,
                self.settings.get(CONF_POSITION_GLASS_TOP),
                self.settings.get(CONF_POSITION_GLASS_BOTTOM),
                int(self.settings[CONF_LIFT_CHANGE]),
            )
        )

    def _lift(self, action: ShadeAction, now: datetime) -> int:
        """The lift for a new shade command (fixed, or from the open limit)."""
        if action.lift_mode == LIFT_OPEN_LIMIT:
            wanted = self._open_limit_position()
            if wanted is not None:
                self.follower.position, self.follower.moved_at = wanted, now
                self.follower.pending = False
                return wanted
        position = self._within(action.position)
        self.follower.position, self.follower.moved_at = position, now
        return position

    def _block_sun(self) -> TiltResult | None:
        if self.test is not None and self.test.has(IN_PROFILE_ANGLE):
            self.profile_angle = self.test.get(IN_PROFILE_ANGLE)
        else:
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
            int(self.settings[CONF_RETILT_CHANGE]),
            self.tilt_steps,
        )
        return self.tilt_info

    @property
    def tilt_steps(self) -> int | None:
        """The steps from open to closed slats, if they turn in steps."""
        steps = self.settings.get(CONF_TILT_STEPS)
        return int(steps) if steps else None

    def _rehome_due(self, tilt_now: int | None, tilt: int) -> bool:
        """Whether a re-tilt by steps closes the slats fully first: after
        enough re-tilts since they were last at an end, while the blind is
        fully down (there the motor stops by itself when they are closed,
        which ends any drift). Not when they are or go closed anyway."""
        rehome = self.settings.get(CONF_TILT_REHOME)
        rehome = DEFAULT_TILT_REHOME if rehome is None else int(rehome)
        if not self.tilt_steps or rehome < 1 or self.step_tilts < rehome:
            return False
        if tilt <= 0 or tilt_now in (None, 0):
            return False
        state = self.cover_state()
        return state is not None and state.attributes.get("current_position") == 0

    def _tilt(self, action: ShadeAction, now: datetime) -> int:
        """The tilt for a new shade command (fixed, or blocking the sun)."""
        if action.tilt_mode == TILT_BLOCK_SUN and (result := self._block_sun()):
            return result.tilt
        if action.tilt_mode == TILT_BLOCK_SUN and self.tilt_sent is not None:
            return self.tilt_sent  # profile angle unknown: keep the tilt
        return tilt_to_step(action.tilt, self.tilt_steps)

    def _follow_sun(self, action: ShadeAction, now: datetime) -> None:
        """While the blind stays in shade: lift and tilt updates."""
        # An executed test with "skip waits and keeps" doesn't wait out the
        # lift and re-tilt intervals either
        skip = self.test is not None and self.test.skip_delays
        if self.kind == KIND_AWNING:
            if action.action != ACTION_FOLLOW_EXTENSION:
                return
            self.follower.min_interval = (
                timedelta(0) if skip else _minutes(self.settings[CONF_LIFT_INTERVAL])
            )
            position = self.follower.update(now, self._extension_position())
            if position is not None:
                self.seq += 1
                self._submit(self._position(position, None))
            return
        if action.action not in (ACTION_POSITION, ACTION_TILT):
            return
        self.follower.min_interval = (
            timedelta(0) if skip else _minutes(self.settings[CONF_LIFT_INTERVAL])
        )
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
                self._submit(first)
                return
        if (
            action.action == ACTION_TILT
            and action.tilt_mode == TILT_BLOCK_SUN
            and self.follower.position != 100
            and self._supports(CoverEntityFeature.SET_TILT_POSITION)
            and (result := self._block_sun()) is not None
            and should_retilt(
                self._tilt_now(),
                result.tilt,
                self.tilt_at,
                now,
                float(self.settings[CONF_RETILT_CHANGE]),
                timedelta(0) if skip else _minutes(self.settings[CONF_RETILT_INTERVAL]),
                self.tilt_steps,
            )
        ):
            self.seq += 1
            rehome = self._rehome_due(self._tilt_now(), result.tilt)
            command = self._tilt_cmd(result.tilt, now)
            if rehome:
                # Slats closed first, at the end: the steps count from there
                command = Command(
                    self,
                    "set_cover_tilt_position",
                    {"tilt_position": 0},
                    expected="tilt",
                    then=command,
                    seq=self.seq,
                    settle_tilt=0,
                )
            self._submit(command)

    def _tilt_now(self) -> int | None:
        """The tilt a re-tilt starts from: the last one sent, or after a
        restart the slats as they are. So a restart doesn't send the same
        tilt again, which would also start the re-tilt interval anew."""
        if self.tilt_sent is not None:
            return self.tilt_sent
        state = self.cover_state()
        tilt = state.attributes.get("current_tilt_position") if state else None
        return None if tilt is None else int(tilt)

    def _keep_within_limits(self) -> bool:
        """Send the blind back to its lowest or highest position if it's
        outside them.

        Not while one of our commands is still queued for it (ours stay
        within the limits). The target and the last command stay as they
        were. While protected, the highest position counts only if it's set
        to apply then too."""
        state = self.cover_state()
        if (
            state is None
            or self.id in self.controller.queue.pending
            or (position := state.attributes.get("current_position")) is None
        ):
            return False
        if self.kind == KIND_AWNING:
            furthest = self.settings.get(CONF_FURTHEST_OUT)
            if furthest in (None, ""):
                return False
            wanted = min(int(position), int(furthest))
        else:
            wanted = self._within(int(position), self.target)
        if wanted == int(position):
            return False
        _LOGGER.info(
            "%s is at %s %%, outside its position limits: back to %s %%",
            self.cover,
            position,
            wanted,
        )
        self.seq += 1
        self._submit(self._position(wanted, None))
        return True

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
                cause=command.manual,
            )
        )

    @callback
    def on_sent(self, command: Command, context: Context, now: datetime) -> None:
        """A command went out."""
        if command.key is not None:
            self.last_command, self.last_command_at = command.key, now
            self.moved_in_hold = False
            if self.pending_key == command.key:
                self.pending_key = None
        self._count_step_tilt(command)
        if command.then is not None and command.seq == self.seq:
            then = command.then
            self._waiter = self.controller.entry.async_create_background_task(
                self.hass,
                self._after_still(then, command.settle_tilt),
                f"{self.cover} tilt sequence",
            )
        self.controller.save()
        self._notify()

    def _count_step_tilt(self, command: Command) -> None:
        """Slats in steps: count the tilts since they were last at an end.
        A lift move and closed slats with the blind fully down put them
        there."""
        if not self.tilt_steps:
            return
        if command.expected != "tilt":
            if command.service != "stop_cover":
                self.step_tilts = 0
            return
        state = self.cover_state()
        down = state is not None and state.attributes.get("current_position") == 0
        if command.data.get("tilt_position") == 0 and down:
            self.step_tilts = 0
        else:
            self.step_tilts += 1

    async def _after_still(self, then: Command, settle_tilt: int | None) -> None:
        await self.controller.queue.wait_until_still(self.cover)
        if settle_tilt is not None:
            await self.controller.queue.wait_until_tilt(self.cover, settle_tilt)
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
            if self.cover_rows:
                self.refresh()
            return
        self.refresh()

    def _on_cover(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if new is None or new.state == STATE_UNAVAILABLE:
            self._cancel_move_timer()
            self.moves.reset(None)
            self._notify()
            return
        if old is None or old.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            # Back (or first state): doesn't count as a manual move.
            self.override.anchor = _snapshot(new)
            self._cancel_move_timer()
            self.moves.reset(_snapshot(new))
            if self.catch_up:
                self.refresh(force=True)
            return
        before, after = _snapshot(old), _snapshot(new)
        if not changed(before, after):
            return
        now = dt_util.utcnow()
        context = new.context
        sent = self.override.sent_command(
            context.id, context.parent_id, now, before, after, context.user_id
        )
        if (
            sent is not None
            and self.moves.current is not None
            and sent.at < self.moves.current.start
            and sent.context_id not in (context.id, context.parent_id)
        ):
            # Judged by the travel time only, but a hand move began after
            # the command: the change is part of it (its last report can
            # look like ours)
            sent = None
        if sent is not None:
            self.override.follow(sent, after)
        if sent is not None and sent.cause is None:
            # Ours. During a hand move, the anchor stays where the move
            # began (it's judged when it ends), but it ends where we take it
            if self.moves.current is None:
                self.override.anchor = after
                self.moves.change(now, after)
            elif self.moves.change(now, after):
                # Stopped where we took it (sent back): the quiet time runs
                self._quiet()
            return
        # A manual move: by hand, or by a command through the paced cover.
        # Judged when it ends, MOVE_QUIET after the last manual change.
        new_move = self.moves.current is None
        move = self.moves.begin(
            now,
            sent.cause
            if sent is not None and sent.cause
            else cause_of(context.user_id, context.parent_id),
            before,
        )
        if new_move:
            move.latched = any(machine.latched for machine in self.machines)
        if sent is not None:
            move.by_command = True
        elif new_move:
            # Our command still waiting would go out in the middle of it
            self.controller.queue.cancel(self.id)
            self.seq += 1
            self.pending_key = None
        self._cancel_move_timer()
        # Moved outside the limits by someone else (a remote can't stop
        # there): back at once, in every mode, also during a test.
        if self._keep_within_limits():
            move.sent_back = True
        if self.moves.change(now, after):
            self._quiet()
        self._notify()

    def _quiet(self) -> None:
        """The cover stopped during a hand move: it ends after the quiet
        time, unless another manual change comes."""
        self._cancel_move_timer()
        if self.move_quiet:
            self._move_timer = async_call_later(
                self.hass, self.move_quiet, self._on_move_quiet
            )
        else:
            self._end_move()

    def _cancel_move_timer(self) -> None:
        if self._move_timer:
            self._move_timer()
            self._move_timer = None

    @callback
    def _on_move_quiet(self, _now: datetime) -> None:
        self._move_timer = None
        self._end_move()

    def _end_move(self) -> None:
        """No manual change came for MOVE_QUIET: the hand move ends, judged
        from where it began to where the cover stopped."""
        move = self.moves.current
        if move is None or move.final is None:
            self.moves.finish()
            return
        now = dt_util.utcnow()
        final = move.final
        anchor = self.override.anchor or move.origin
        if (
            self.test is None
            and self._resolve(self.without_override.target) == TARGET_HOLD
        ):
            # The rows leave the blind alone now, but the next target must
            # reach it even if it's the last command
            self.moved_in_hold = True
        if self.override.moved_enough(move.origin, final, move.origin):
            if raised(anchor, final, self.override.min_move) and (
                self._end_latches(by_command=move.by_command)
                or self._latch_ended_in(move)
            ):
                move.note(MOVE_HOLD_ENDED)
            else:
                move.note(
                    self._manual_move(now, move.cause, by_command=move.by_command)
                )
        else:
            move.note(MOVE_BELOW_MINIMUM)
            # A command we dropped when the move began goes out now
            self.refresh()
        if self.moves.finish() is not None:
            _LOGGER.debug("%s moved by hand: %s", self.cover, self.moves.last)
            if (
                self.override.active
                and self.moves.last["outcome"] == MOVE_OVERRIDE_STARTED
            ):
                self.override.move = self.moves.last
        self._notify()
        self.controller.save()

    def _end_latches(self, *, by_command: bool = False) -> bool:
        """A hand move up ends the latched rows. Then the rules decide at
        once: no override (an active one ends) and the new target is sent.
        Whether a latch ended. Counts as a manual move does (not during a
        test, with manual moves ignored, in mode manual or while protected;
        during a simulation it does)."""
        if (
            self.test is not None
            or not self.settings[CONF_OVERRIDE_ENABLED]
            or self.mode == MODE_MANUAL
            or self.target == TARGET_PROTECTED
        ):
            return False
        ended = [machine.release() for machine in self.machines]
        if not any(ended):
            return False
        _LOGGER.debug("%s raised by hand: latch ended", self.cover)
        self.override.end()
        if not by_command:
            self.controller.queue.cancel(self.id)
            self.seq += 1
        self.pending_key = None
        # The blind isn't where the last command left it: send the next
        # target even if it's the same as that command
        self.last_command = None
        self.refresh(force=True)
        return True

    def _latch_ended_in(self, move: HandMove) -> bool:
        """A latch held the blind when the move began and is gone now: the
        move ended it, though it was released before the move was judged
        (fully open, a blind can't be raised: the rules decided then).
        Counts as _end_latches would."""
        return (
            move.latched
            and not any(machine.latched for machine in self.machines)
            and self.test is None
            and self.settings[CONF_OVERRIDE_ENABLED]
            and self.mode != MODE_MANUAL
            and self.target != TARGET_PROTECTED
        )

    def _manual_move(
        self,
        now: datetime,
        cause: str,
        *,
        by_command: bool = False,
    ) -> str:
        """A cover change that wasn't ours: start an override, if one can.
        by_command: caused by a paced cover's command (which already dropped
        the rules' pending command; later ones of its own stay). What the
        move led to (MOVE_*)."""
        # During an executed test, moves by hand don't start an override.
        if self.test is not None:
            return MOVE_TEST
        if not self.settings[CONF_OVERRIDE_ENABLED]:
            return MOVE_IGNORED
        if self.override.active:
            return MOVE_OVERRIDE_ON
        if self.mode == MODE_MANUAL:
            return MOVE_MODE_MANUAL
        if self.target == TARGET_PROTECTED:
            return MOVE_PROTECTED
        target = self._resolve(self.without_override.target)
        # During a hold, an override that ends when the target changes
        # would change nothing: the rows already leave the blind alone,
        # and a new target ends the override anyway.
        if (
            target == TARGET_HOLD
            and self.settings[CONF_OVERRIDE_END] == END_TARGET_CHANGE
        ):
            return MOVE_DURING_HOLD
        _LOGGER.debug("%s moved by %s: manual override", self.cover, cause)
        self.override.start(
            now,
            target,
            cause,
            self.settings[CONF_OVERRIDE_END],
            float(self.settings[CONF_OVERRIDE_MINUTES]),
            _parse_time(self.settings[CONF_OVERRIDE_TIME]),
            dt_util.now(),
        )
        if not by_command:
            self.controller.queue.cancel(self.id)
            self.seq += 1
        self.pending_key = None
        self.refresh()
        return MOVE_OVERRIDE_STARTED

    # --- user actions ----------------------------------------------------

    @callback
    def manual_command(
        self, service: str, data: dict[str, Any], context: Context | None
    ) -> None:
        """A command through the paced cover (cover.py): a person's or an
        automation's, not the rules'.

        It goes into the send queue, replacing a command still waiting for
        this blind. Stop goes out at once. The position limits apply, as to
        the rules' commands. The cover changes it causes are manual moves:
        they start an override as a manual move would (only where one would
        start, and only once the blind moved the minimum change).
        """
        context = context or Context()
        # Without a user or an automation behind it, it's still a person's
        automation = context.parent_id and not context.user_id
        cause = CAUSE_AUTOMATION if automation else CAUSE_USER
        self.controller.queue.cancel(self.id)
        self.seq += 1
        if self._waiter:
            self._waiter.cancel()
            self._waiter = None
        command = self._manual(service, data)
        command.manual = cause
        _LOGGER.debug("%s: %s from its paced cover", self.cover, service)
        if service in ("stop_cover", "stop_cover_tilt"):
            self.controller.queue.send_now(command)
        else:
            self._submit(command)

    def _manual(self, service: str, data: dict[str, Any]) -> Command:
        """The command for a paced cover's command, within the limits."""
        awning = self.kind == KIND_AWNING
        match service:
            case "close_cover":
                lowest = None if awning else self.lowest_position()
                if lowest is not None:
                    return self._position(lowest, None)
                return self._cmd("close_cover", None, "closed")
            case "open_cover":
                if awning and self.settings.get(CONF_FURTHEST_OUT) not in (None, ""):
                    return self._position(int(self.settings[CONF_FURTHEST_OUT]), None)
                highest = None if awning else self.highest_position()
                if highest is not None:
                    return self._position(self._within(100), None)
                return self._cmd("open_cover", None, "open")
            case "set_cover_position":
                position = int(data["position"])
                if awning and self.settings.get(CONF_FURTHEST_OUT) not in (None, ""):
                    position = min(position, int(self.settings[CONF_FURTHEST_OUT]))
                return self._position(
                    position if awning else self._within(position), None
                )
            case "set_cover_tilt_position":
                return Command(self, service, dict(data), expected="tilt", seq=self.seq)
            case "open_cover_tilt" | "close_cover_tilt":
                return self._cmd(service, None, "tilt")
        return self._cmd(service, None, "any")

    @callback
    def set_mode(self, mode: str, send: bool = True) -> None:
        """Set the mode and end an override. send: re-send the target, even
        for the same mode. Without: send nothing now and take the blind as
        it is (a command still waiting for it is dropped); a later change of
        the target is sent as usual."""
        self.mode = mode
        self.override.end()
        for machine in self.machines:
            machine.release()
        if send:
            self.refresh(force=True, immediate=True)
            return
        self.controller.queue.cancel(self.id)
        self.seq += 1
        self.pending_key = None
        if self._waiter:
            self._waiter.cancel()
            self._waiter = None
        self.refresh(immediate=True, send=False)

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
                self.drying_until,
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

    def inputs(self) -> dict[str, str | list[str]]:
        """The blind's input entities by setting, those that are set: the
        house's occupancy sensors if the blind has none of its own. Rule
        conditions aren't included."""
        found: dict[str, str | list[str]] = {
            key: self.settings[key] for key in ENTITY_SETTINGS if self.settings.get(key)
        }
        for key, entities in (
            (CONF_EXTRA_WIND_SENSORS, self.settings.get(CONF_EXTRA_WIND_SENSORS)),
            (CONF_WINDOW_SENSORS, self.window_sensors),
            (CONF_OCCUPANCY_SENSORS, self.occupancy_sensors),
        ):
            if entities:
                found[key] = list(entities)
        return found

    def pending_until(self) -> datetime | None:
        """When the next wait or keep ends."""
        return next_deadline(self.machines)

    def trace(
        self,
        machines: Sequence[RuleMachine] | None = None,
        conds: Sequence[bool | None] | None = None,
    ) -> list[str]:
        """Each rule's state, for the target sensor."""
        if machines is None or conds is None:
            machines, conds = self.machines, self.conds
        forced = self.test.rows if self.test is not None else {}
        lines = []
        for i, (rule, machine, cond) in enumerate(
            zip(self.rules, machines, conds, strict=True)
        ):
            line = f"{i + 1}. {rule.get(RULE_NAME) or rule[RULE_ID]}: "
            line += machine.describe(cond)
            simulates = rule[RULE_TARGET] == TARGET_SIMULATION
            if simulates and (machine.winning or cond is None):
                line += " (simulation)"
            if rule[RULE_ID] in forced:
                line += f" (test: {'true' if forced[rule[RULE_ID]] else 'false'})"
            lines.append(line)
        return lines

    # --- test mode -------------------------------------------------------

    @callback
    def simulate(self, test: TestInputs) -> TestResult:
        """What the blind would do now with these test inputs. Nothing is
        sent and the blind is left as it was; its rule machines go on from
        their current states, so pending waits and keeps count (unless the
        test skips delays)."""
        now = dt_util.utcnow()
        saved = self.test
        self.test = test
        try:
            conds = self._conditions()
            machines = copy.deepcopy(self.machines)
            for i, (machine, cond) in enumerate(zip(machines, conds, strict=True)):
                machine.update(now, self._input(i, cond), test.skip_delays)
            decision = decide(self.rules, machines, conds)
            target = self._resolve(decision.target)
            step, reason, action, key = self._plan(
                target, decision.rule, False, decision.simulation
            )
            command = (
                self._dry_command(target, action, key, now) if key is not None else None
            )
            return TestResult(
                target,
                decision,
                self.trace(machines, conds),
                reason,
                describe_command(command),
                step == "send",
            )
        finally:
            self.test = saved

    @callback
    def start_test(self, test: TestInputs) -> TestResult:
        """Run the blind on these test inputs and send its commands, until
        stop_test() or TEST_TIMEOUT after the last change. Starting re-sends
        the target; later changes send only what changed."""
        first = self.test is None
        self.test = TestInputs(
            dict(test.values), dict(test.rows), True, test.skip_delays
        )
        self.submitted = None
        if self._test_timer:
            self._test_timer()
        self.test_until = dt_util.utcnow() + TEST_TIMEOUT
        self._test_timer = async_track_point_in_utc_time(
            self.hass, self._on_test_timeout, self.test_until
        )
        _LOGGER.info("%s: test %s", self.name, "started" if first else "changed")
        self.refresh(force=first)
        return self.test_result()

    def live_inputs(self) -> dict[str, Any]:
        """The real inputs, also while a test is executed."""
        saved, self.test = self.test, None
        try:
            return {
                IN_SUN: self.sun_input(),
                IN_SEASON: self.season_input(),
                IN_HOT: self.hot_input(),
                IN_WIND: self.wind_active(),
                IN_RAIN: self.rain_active(),
                IN_WINDOW: self.window_input(),
                IN_OCCUPIED: self.occupied_input(),
                IN_MASTER: self.master_on(),
                IN_OVERRIDE: self.override_active(),
                IN_LOWEST_WHILE: self._on(CONF_LOWEST_WHILE, True),
                IN_HIGHEST_WHILE: self._on(CONF_HIGHEST_WHILE, True),
                IN_MODE: self.mode,
            }
        finally:
            self.test = saved

    @callback
    def stop_test(self) -> None:
        """End an executed test: back to the real inputs, and the real
        target re-sent."""
        if self.test is None:
            return
        if self._test_timer:
            self._test_timer()
            self._test_timer = None
        self.test = None
        self.test_until = None
        _LOGGER.info("%s: test ended", self.name)
        self.refresh(force=True, immediate=True)

    @callback
    def _on_test_timeout(self, now: datetime) -> None:
        self._test_timer = None
        _LOGGER.info("%s: test timed out", self.name)
        self.stop_test()

    def test_result(self) -> TestResult:
        """What the blind decided and queued in an executed test."""
        return TestResult(
            self.target,
            self.decision,
            self.trace(),
            self.reason,
            describe_command(self.submitted),
            self.submitted is not None,
            self.test_until,
        )


def _parse_time(value: Any) -> time:
    if isinstance(value, time):
        return value
    parsed = dt_util.parse_time(str(value))
    return parsed or time(7, 0)
