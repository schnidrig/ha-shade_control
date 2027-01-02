"""The decision engine: one small state machine per rule, highest wins.

Pure logic, no Home Assistant objects, so it can be tested with plain
values and explicit times. blind.py feeds it the condition results and
schedules the next deadline it reports.

Each rule moves between four states (docs/internals.md, "State machine"):

    Inactive -> Entering (condition true, wait pending) -> Active
    Active -> Leaving (condition false, keep pending) -> Inactive

The blind's target is the first rule, top to bottom, that is Active or
Leaving. A condition result of None (unknown, only the sun sensor and
window blind conditions produce it) freezes the rule: its state stays, its timer stops,
and while it isn't Active or Leaving it blocks the rules below it (hold).

A row with *keep until raised by hand* (latch) goes from Active to Leaving
without an end time (or its keep time as the latest end) and stays there
until release() (a hand move up, set_mode), its "keep only while"
conditions stop holding, or the keep time ends. Unlike a timed keep, a
latch isn't dropped by an immediate update (restart, re-send).

Also here: the shading season and the hot season (numeric sensor with
hysteresis, or a binary sensor) and wind and rain protection (any sensor
on, then a hold time).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from .const import TARGET_HOLD, TARGET_SIMULATION


class RuleState(StrEnum):
    """State of one rule's machine."""

    INACTIVE = "inactive"
    ENTERING = "entering"
    ACTIVE = "active"
    LEAVING = "leaving"


@dataclass(frozen=True)
class RuleInput:
    """What a rule's machine needs for one step.

    cond: the rule's condition (None: unknown, freeze).
    wait/keep: the delays; wait_enabled/keep_enabled: their "only while"
    conditions (a delay applies only while its condition holds).
    latch: keep until raised by hand (keep, if any, is the latest end).
    """

    cond: bool | None
    wait: timedelta = timedelta(0)
    wait_enabled: bool = True
    keep: timedelta = timedelta(0)
    keep_enabled: bool = True
    latch: bool = False


@dataclass
class RuleMachine:
    """The state machine of one rule."""

    state: RuleState = RuleState.INACTIVE
    until: datetime | None = None
    # Leaving because of a latch (until: its latest end, or None)
    latched: bool = False

    @property
    def winning(self) -> bool:
        """Whether this rule sets the target (if no rule above does)."""
        return self.state in (RuleState.ACTIVE, RuleState.LEAVING)

    def update(self, now: datetime, inp: RuleInput, immediate: bool = False) -> None:
        """Move to the state that the condition and the time call for.

        immediate: skip waits and keeps (entering a mode, a forced re-send,
        a restart): a rule whose condition holds becomes Active, any other
        Inactive.
        """
        if inp.cond is None:
            if not self.latched:
                self.until = None
            return
        # Loop: one call may pass through several states (e.g. Inactive,
        # Entering with no wait, Active).
        for _ in range(4):
            before = self.state
            self._step(now, inp, immediate)
            if self.state == before:
                return

    def _step(self, now: datetime, inp: RuleInput, immediate: bool) -> None:
        wait = inp.wait > timedelta(0) and inp.wait_enabled and not immediate
        keep = inp.keep > timedelta(0) and inp.keep_enabled and not immediate
        match self.state:
            case RuleState.INACTIVE:
                if inp.cond:
                    if wait:
                        self.state, self.until = RuleState.ENTERING, now + inp.wait
                    else:
                        self.state, self.until = RuleState.ACTIVE, None
            case RuleState.ENTERING:
                if not inp.cond:
                    self.state, self.until = RuleState.INACTIVE, None
                elif not wait:
                    self.state, self.until = RuleState.ACTIVE, None
                elif self.until is None:  # resumed after an unknown condition
                    self.until = now + inp.wait
                elif now >= self.until:
                    self.state, self.until = RuleState.ACTIVE, None
            case RuleState.ACTIVE:
                if not inp.cond:
                    if inp.latch and inp.keep_enabled:
                        self.state, self.latched = RuleState.LEAVING, True
                        self.until = now + inp.keep if inp.keep > timedelta(0) else None
                    elif keep:
                        self.state, self.until = RuleState.LEAVING, now + inp.keep
                    else:
                        self.state, self.until = RuleState.INACTIVE, None
            case RuleState.LEAVING:
                if inp.cond:
                    self.state, self.until = RuleState.ACTIVE, None
                    self.latched = False
                elif self.latched:
                    if (
                        not inp.latch
                        or not inp.keep_enabled
                        or (self.until is not None and now >= self.until)
                    ):
                        self.release()
                elif not keep:
                    self.state, self.until = RuleState.INACTIVE, None
                elif self.until is None:
                    self.until = now + inp.keep
                elif now >= self.until:
                    self.state, self.until = RuleState.INACTIVE, None

    def restore_latch(self, until: datetime | None) -> None:
        """A latch saved before a restart."""
        self.state, self.until, self.latched = RuleState.LEAVING, until, True

    def release(self) -> bool:
        """End a latch (a hand move up, set_mode): Leaving → Inactive.
        Whether there was one."""
        if not self.latched:
            return False
        self.state, self.until, self.latched = RuleState.INACTIVE, None, False
        return True

    def describe(self, cond: bool | None) -> str:
        """One line for the target sensor's trace."""
        if self.latched:
            if self.until:
                latest = self.until.isoformat(timespec="seconds")
                return f"leaving until raised by hand (at the latest {latest})"
            return "leaving until raised by hand"
        if self.state in (RuleState.ENTERING, RuleState.LEAVING) and self.until:
            return f"{self.state} until {self.until.isoformat(timespec='seconds')}"
        if cond is None and not self.winning:
            return f"{self.state} (unknown: hold)"
        return str(self.state)


@dataclass(frozen=True)
class Decision:
    """The result of a rule list: which rule won and what it asks for.

    index: position of the winning rule (None: none won, or held by an
    unknown condition); target: the rule's target, or hold. simulation:
    the "simulation" row above it that applies (its index and the row), if
    any: then nothing is sent.
    """

    target: str
    index: int | None
    rule: dict[str, Any] | None
    simulation: tuple[int, dict[str, Any]] | None = None


def decide(
    rules: Sequence[dict[str, Any]],
    machines: Sequence[RuleMachine],
    conds: Sequence[bool | None],
    skip: Callable[[dict[str, Any]], bool] | None = None,
) -> Decision:
    """The first rule, top to bottom, that is Active or Leaving.

    A rule with an unknown condition that isn't winning holds (blocks the
    rules below). A "simulation" row never wins: the first one that applies
    (or is unknown: the cautious side) marks the result as simulated, and
    the rows below decide. skip: rules to leave out (for the target "as if
    the override row weren't there").
    """
    simulation: tuple[int, dict[str, Any]] | None = None
    for index, (rule, machine, cond) in enumerate(
        zip(rules, machines, conds, strict=True)
    ):
        if skip is not None and skip(rule):
            continue
        if rule["target"] == TARGET_SIMULATION:
            if simulation is None and (machine.winning or cond is None):
                simulation = (index, rule)
            continue
        if machine.winning:
            return Decision(rule["target"], index, rule, simulation)
        if cond is None:
            return Decision(TARGET_HOLD, index, rule, simulation)
    return Decision(TARGET_HOLD, None, None, simulation)


def next_deadline(machines: Sequence[RuleMachine]) -> datetime | None:
    """The earliest pending wait or keep."""
    times = [m.until for m in machines if m.until is not None]
    return min(times) if times else None


class ShadingSeason:
    """Whether it is shading season: a numeric sensor with hysteresis, or a
    binary sensor as it is.

    Also the hot season (another threshold, starting out of season).
    Numeric: out of season once T drops below threshold - hysteresis, in
    season again once T >= threshold. Unknown keeps the last state.

    override (set by hand) wins over the sensor, which is still followed
    underneath (automatic).
    """

    def __init__(
        self, threshold: float = 16.0, hysteresis: float = 1.0, active: bool = True
    ) -> None:
        """Start in season (default) or out of it, until the first reading."""
        self.threshold = threshold
        self.hysteresis = hysteresis
        self.automatic = active
        self.override: bool | None = None

    @property
    def active(self) -> bool:
        """Whether it is season: as set by hand, else as the sensor says."""
        return self.automatic if self.override is None else self.override

    def update_numeric(self, value: float | None) -> bool:
        """The state after a new temperature (None: unknown)."""
        if value is not None:
            if self.automatic and value < self.threshold - self.hysteresis:
                self.automatic = False
            elif not self.automatic and value >= self.threshold:
                self.automatic = True
        return self.active

    def update_binary(self, on: bool | None) -> bool:
        """The state after a new binary reading (None: unknown)."""
        if on is not None:
            self.automatic = on
        return self.active


class ProtectionState(StrEnum):
    """State of wind or rain protection."""

    CALM = "calm"
    ACTIVE = "active"  # a sensor is on
    HOLD = "hold"


@dataclass
class Protection:
    """Wind or rain protection: Calm, Active while any sensor is on, Hold
    for hold_time after all are off (protection stays on during Hold).
    Unknown sensors keep their last state."""

    hold_time: timedelta = timedelta(minutes=10)
    state: ProtectionState = ProtectionState.CALM
    until: datetime | None = None
    readings: dict[str, bool] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        """Whether protection is on (Active or Hold)."""
        return self.state != ProtectionState.CALM

    def update(self, now: datetime, readings: dict[str, bool | None]) -> bool:
        """The state after new readings (None: unknown, keep the last)."""
        for entity_id, on in readings.items():
            if on is not None:
                self.readings[entity_id] = on
        on = any(self.readings.get(e, False) for e in readings)
        if on:
            self.state, self.until = ProtectionState.ACTIVE, None
        elif self.state == ProtectionState.ACTIVE:
            if self.hold_time > timedelta(0):
                self.state, self.until = ProtectionState.HOLD, now + self.hold_time
            else:
                self.state, self.until = ProtectionState.CALM, None
        elif self.state == ProtectionState.HOLD and self.until and now >= self.until:
            self.state, self.until = ProtectionState.CALM, None
        return self.active
