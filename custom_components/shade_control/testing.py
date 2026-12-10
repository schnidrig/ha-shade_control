"""Test mode: a blind's inputs set by hand (docs/testing.md, docs/internals.md).

A test sets some of one blind's inputs and leaves the rest live. It runs
either as a simulation (the blind works out what it would do, nothing is
sent, the blind itself carries on as before) or executed (the blind runs
on the test inputs and really sends its commands, until the test ends).

Pure logic: the inputs, reading them from the test form, and describing a
command. blind.py reads the inputs through TestInputs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from .const import (
    CONF_HIGHEST_WHILE,
    CONF_LOWEST_WHILE,
    CONF_OPEN_DELAY_ENABLE,
    CONF_SHADE_DELAY_ENABLE,
)

if TYPE_CHECKING:
    from .controller import Command
    from .engine import Decision

# An executed test ends this long after its last change.
TEST_TIMEOUT = timedelta(minutes=30)

LIVE = "live"
ON = "on"
OFF = "off"
UNKNOWN = "unknown"

# The inputs a test can set
IN_SUN = "sun"
IN_SEASON = "season"
IN_HOT = "hot"
IN_WIND = "wind"
IN_RAIN = "rain"
IN_WINDOW = "window"
IN_OCCUPIED = "occupied"
IN_MASTER = "master"
IN_OVERRIDE = "override"
IN_MODE = "mode"
IN_SHADE_DELAY_ENABLE = CONF_SHADE_DELAY_ENABLE
IN_OPEN_DELAY_ENABLE = CONF_OPEN_DELAY_ENABLE
IN_LOWEST_WHILE = CONF_LOWEST_WHILE
IN_HIGHEST_WHILE = CONF_HIGHEST_WHILE
IN_PROFILE_ANGLE = "profile_angle"
IN_OPEN_LIMIT = "open_limit"

# Inputs that can also be unknown (live, on, off, unknown)
UNKNOWN_INPUTS = [IN_SUN, IN_WINDOW]
# On/off inputs (live, on, off)
SWITCH_INPUTS = [
    IN_SEASON,
    IN_HOT,
    IN_WIND,
    IN_RAIN,
    IN_OCCUPIED,
    IN_MASTER,
    IN_OVERRIDE,
    IN_SHADE_DELAY_ENABLE,
    IN_OPEN_DELAY_ENABLE,
    IN_LOWEST_WHILE,
    IN_HIGHEST_WHILE,
]
NUMBER_INPUTS = [IN_PROFILE_ANGLE, IN_OPEN_LIMIT]

# Form fields besides the inputs
F_EXECUTE = "execute"
F_SKIP_DELAYS = "skip_delays"
F_END = "end"
F_ROWS_ON = "rows_on"
F_ROWS_OFF = "rows_off"
SECTION_INPUTS = "inputs"
SECTION_ROWS = "rows"


@dataclass
class TestInputs:
    """What a test sets. An input missing from values is live.

    values: input -> value (bool, None for an unknown sun sensor or window,
    a mode, or a number). rows: rule id -> the row's forced result.
    """

    __test__ = False  # not a pytest test class

    values: dict[str, Any] = field(default_factory=dict)
    rows: dict[str, bool] = field(default_factory=dict)
    execute: bool = False
    skip_delays: bool = False

    def has(self, key: str) -> bool:
        """Whether the test sets this input."""
        return key in self.values

    def get(self, key: str) -> Any:
        """The test's value of an input (check has() first)."""
        return self.values[key]

    def as_dict(self) -> dict[str, Any]:
        """For the target sensor's test attribute."""
        return {
            "execute": self.execute,
            "skip_delays": self.skip_delays,
            "inputs": dict(self.values),
            "rows": dict(self.rows),
        }


def from_form(user_input: Mapping[str, Any]) -> TestInputs:
    """The test form's answers as test inputs (raises ValueError when a row
    is forced both true and false)."""
    inputs = user_input.get(SECTION_INPUTS) or {}
    values: dict[str, Any] = {}
    for key in UNKNOWN_INPUTS:
        value = inputs.get(key, LIVE)
        if value != LIVE:
            values[key] = None if value == UNKNOWN else value == ON
    for key in SWITCH_INPUTS:
        value = inputs.get(key, LIVE)
        if value != LIVE:
            values[key] = value == ON
    mode = inputs.get(IN_MODE, LIVE)
    if mode != LIVE:
        values[IN_MODE] = mode
    for key in NUMBER_INPUTS:
        if inputs.get(key) not in (None, ""):
            values[key] = float(inputs[key])
    rows_section = user_input.get(SECTION_ROWS) or {}
    rows_on = set(rows_section.get(F_ROWS_ON) or [])
    rows_off = set(rows_section.get(F_ROWS_OFF) or [])
    if rows_on & rows_off:
        raise ValueError("row forced both true and false")
    rows = {r: True for r in rows_on} | {r: False for r in rows_off}
    return TestInputs(
        values,
        rows,
        execute=bool(user_input.get(F_EXECUTE)),
        skip_delays=bool(user_input.get(F_SKIP_DELAYS)),
    )


def describe_command(command: Command | None) -> str | None:
    """A cover command in one line, the second step of a tilt sequence
    included: "set_cover_position (position 40), then ..."."""
    if command is None:
        return None
    parts = []
    step: Command | None = command
    while step is not None:
        data = ", ".join(f"{k} {v}" for k, v in step.data.items())
        parts.append(f"{step.service} ({data})" if data else step.service)
        step = step.then
    return ", then ".join(parts)


@dataclass(frozen=True)
class TestResult:
    """What a blind does (executed) or would do (simulated) in a test.

    command: the command for the target (None: none, e.g. hold); sent: it
    goes out now (False: unchanged, held, master off or cover unavailable,
    see reason). until: when an executed test ends by itself.
    """

    __test__ = False  # not a pytest test class

    target: str
    decision: Decision
    trace: list[str]
    reason: str
    command: str | None
    sent: bool
    until: datetime | None = None
