"""Shade-action geometry: tilt that blocks the sun, lift that follows the
open limit. Pure functions and small state holders, no Home Assistant.

Tilt that blocks the sun (docs/internals.md): for horizontal slats of
width w and spacing s, direct sun at profile angle e is just blocked at the
cut-off angle

    beta = arcsin((s / w) * cos e) - e      (from horizontal, degrees)

High sun gives beta <= 0 (horizontal slats suffice; slats that open
beyond horizontal may open further, as far as the calibration goes). If (s/w)*cos e > 1,
even closed slats can't block it: close fully.

Lift that follows the open limit: the open-limit sensor says how much of
the glass, from the bottom, may stay uncovered (100 = nothing to cover).
HA covers use 100 = open.

Both are rounded to the safe side: down (more closed, lower) to a multiple
of the minimum change. A blind that follows the sun in steps then lags on
the side that keeps the sun out, rather than letting it in until the next
step (when the sun sinks during the afternoon). Moves to the safe side are
made from any change, moves the other way only from the minimum change.

An awning that follows the clear-sky extension works the other way round:
its safe side is further out, so it is rounded up and follows a change out
at once, a change in only from the minimum change (or fully in).

Slats that turn in whole motor steps (some blind controllers turn the
slats by a number of steps, N from open to closed): only N + 1 tilts
exist, 100 - 100 k / N for k steps closed. Block the sun rounds to the
next step on the safe side, a fixed tilt to the nearest step, and a re-tilt
must change the step. Repeated steps drift; the slats are re-homed by
closing them fully while the blind is down, where the motor stops by
itself (docs/internals.md).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
import math

# Default calibration (measured on a common blind): tilt 100 % = slats a
# little beyond horizontal (-2 deg), 0 % = closed (vertical); the angle
# doesn't follow the % evenly.
DEFAULT_CALIBRATION: tuple[tuple[float, float], ...] = (
    (-2.0, 100.0),
    (15.0, 75.0),
    (31.0, 50.0),
    (54.0, 25.0),
    (90.0, 0.0),
)


def step_down(value: float, step: int | None) -> int:
    """value (%) rounded to the safe side: down to a multiple of step.

    100 stays 100 (fully open, or the slats as open as they go, is only
    asked for when it's safe). step None or below 1: rounded normally.
    """
    if value >= 100:
        return 100
    if step is None or step < 1:
        return round(value)
    return max(math.floor(value / step + 1e-9) * step, 0)


def step_up(value: float, step: int | None) -> int:
    """value (%) rounded to an awning's safe side: up (further out) to a
    multiple of step, at most 100. 0 stays 0 (fully in is only asked for
    when nothing needs shade). step None or below 1: rounded normally."""
    if value <= 0:
        return 0
    if step is None or step < 1:
        return min(round(value), 100)
    return min(math.ceil(value / step - 1e-9) * step, 100)


def tilt_steps_closed(tilt: float, steps: int) -> float:
    """How many of the steps (open to closed) a tilt % is from open."""
    return (100 - min(max(tilt, 0.0), 100.0)) * steps / 100


def step_tilt(closed: int, steps: int) -> int:
    """The tilt % for a number of steps closed: a whole % the controller
    rounds back to exactly this step (the error is < 1 / 100 of a step for
    up to 50 steps)."""
    return round(100 - 100 * closed / steps)


def tilt_to_step(tilt: float, steps: int | None) -> int:
    """A tilt % on the nearest step (a fixed tilt). steps None or below 1:
    rounded normally."""
    if steps is None or steps < 1:
        return round(tilt)
    return step_tilt(math.floor(tilt_steps_closed(tilt, steps) + 0.5), steps)


def tilt_step_down(tilt: float, steps: int) -> int:
    """A tilt % on the next step to the safe side (more closed). 100 stays
    100 (as open as the slats go is only asked for when it's safe). A tilt
    within half a % of a step is on it (a step's whole % is that close)."""
    if tilt >= 100:
        return 100
    slack = steps / 200 + 1e-9
    return step_tilt(math.ceil(tilt_steps_closed(tilt, steps) - slack), steps)


def cutoff_angle(profile: float, width: float, spacing: float) -> float | None:
    """The slat angle (degrees from horizontal) that just blocks direct sun.

    None: the sun can't be blocked even by closed slats (close fully).
    """
    if width <= 0:
        return None
    eps = math.radians(profile)
    ratio = spacing / width * math.cos(eps)
    if ratio > 1:
        return None
    return math.degrees(math.asin(max(-1.0, ratio)) - eps)


def parse_calibration(
    points: Sequence[Sequence[float]] | None,
) -> list[tuple[float, float]]:
    """Calibration points (angle in degrees, tilt %), sorted by angle.

    At least two points; anything else gives the default.
    """
    try:
        parsed = sorted((float(a), float(t)) for a, t in points or ())
    except (TypeError, ValueError):
        parsed = []
    if len(parsed) < 2 or len({a for a, _ in parsed}) < len(parsed):
        return list(DEFAULT_CALIBRATION)
    return parsed


def angle_to_tilt(angle: float, calibration: Sequence[tuple[float, float]]) -> float:
    """The cover's tilt % for a slat angle, piecewise linear between the
    calibration points; clamped to the first and last point."""
    points = list(calibration)
    if angle <= points[0][0]:
        return points[0][1]
    if angle >= points[-1][0]:
        return points[-1][1]
    for (a0, t0), (a1, t1) in zip(points, points[1:], strict=False):
        if a0 <= angle <= a1:
            return t0 + (t1 - t0) * (angle - a0) / (a1 - a0)
    return points[-1][1]  # pragma: no cover


@dataclass(frozen=True)
class TiltResult:
    """What "block the sun" computes, also shown as attributes."""

    tilt: int
    cutoff: float | None  # None: can't be blocked
    angle: float  # the slat angle used (cut-off + margin, limited)
    steps_closed: int | None = None  # slats in steps: steps from open


def block_sun_tilt(
    profile: float,
    width: float,
    spacing: float,
    calibration: Sequence[tuple[float, float]],
    margin: float = 5.0,
    min_angle: float | None = None,
    step: int | None = None,
    tilt_steps: int | None = None,
) -> TiltResult:
    """The tilt % that blocks direct sun at this profile angle.

    The slats open as far as the calibration goes (its first angle, which
    may be beyond horizontal: negative), or to min_angle. With tilt_steps
    (slats that turn in whole steps), the tilt is the next step to the
    safe side; otherwise, with step, it is rounded down (more closed) to a
    multiple of it."""
    closed_angle = calibration[-1][0]
    cutoff = cutoff_angle(profile, width, spacing)
    if cutoff is None:
        angle = closed_angle
    else:
        angle = max(cutoff + margin, calibration[0][0])
        if min_angle is not None:
            angle = max(angle, min_angle)
        angle = min(angle, closed_angle)
    tilt = angle_to_tilt(angle, calibration)
    if tilt_steps:
        stepped = tilt_step_down(tilt, tilt_steps)
        closed = round(tilt_steps_closed(stepped, tilt_steps))
        return TiltResult(stepped, cutoff, angle, closed)
    return TiltResult(step_down(tilt, step), cutoff, angle)


def should_retilt(
    current: int | None,
    new: int,
    last_at: datetime | None,
    now: datetime,
    min_change: float = 5,
    min_interval: timedelta = timedelta(minutes=10),
    tilt_steps: int | None = None,
) -> bool:
    """Whether to send a new tilt: it is more closed (any change), or more
    open by at least min_change, and the last re-tilt was at least
    min_interval ago. With tilt_steps, the slats must also end up on
    another step (a tilt on the same step doesn't turn them)."""
    if current is None:
        return True
    if tilt_steps and tilt_to_step(new, tilt_steps) == tilt_to_step(
        current, tilt_steps
    ):
        return False
    if new == current or (new > current and new - current < min_change):
        return False
    return last_at is None or now - last_at >= min_interval


def open_limit_to_position(
    limit: float,
    glass_top: float | None = None,
    glass_bottom: float | None = None,
    step: int | None = None,
) -> int:
    """The cover position (100 = open) for an open limit in %.

    Without calibration the blind's travel matches the glass, so position =
    open limit. With the positions at which the blind's bottom edge is at
    the top and the bottom of the glass, linear between them. 100 % always
    opens fully. With step, the position is rounded down (lower) to a
    multiple of it.
    """
    limit = min(max(limit, 0.0), 100.0)
    if limit >= 100:
        return 100
    if glass_top is None or glass_bottom is None:
        return step_down(limit, step)
    return step_down(glass_bottom + (glass_top - glass_bottom) * limit / 100, step)


@dataclass
class LiftFollower:
    """The lift position that follows the open limit, without moving every
    minute.

    The open limit is geometry, so there is nothing to wait out: a change
    is followed in either direction, at least min_interval after the last
    move. Down (more covered), any change; up, only one of at least
    min_change (except to 100: fully open). A change that comes too soon is
    made once the interval has passed.
    """

    min_change: float = 5
    min_interval: timedelta = timedelta(minutes=10)
    position: int | None = None  # the last position sent
    moved_at: datetime | None = None
    pending: bool = False  # a change waits for the interval
    # An awning: the safe side is up (further out), the free end 0 (in)
    safe_up: bool = False

    def update(self, now: datetime, wanted: int | None) -> int | None:
        """The position to send now, or None (keep the current one).

        wanted None: the sensor is unknown, keep the position.
        """
        if wanted is None:
            self.pending = False
            return None
        if self.position is None:
            return self._move(now, wanted)
        change = abs(wanted - self.position)
        if self.safe_up:
            unsafe = wanted < self.position and wanted > 0
        else:
            unsafe = wanted > self.position and wanted < 100
        if change == 0 or (unsafe and change < self.min_change):
            self.pending = False
            return None
        if self.moved_at is not None and now - self.moved_at < self.min_interval:
            self.pending = True
            return None
        return self._move(now, wanted)

    def _move(self, now: datetime, position: int) -> int:
        self.position, self.moved_at, self.pending = position, now, False
        return position

    def next_check(self) -> datetime | None:
        """When a waiting change may be made."""
        if not self.pending or self.moved_at is None:
            return None
        return self.moved_at + self.min_interval
