"""Shade-action geometry: tilt that blocks the sun, lift that follows the
open limit. Pure functions and small state holders, no Home Assistant.

Tilt that blocks the sun (docs/shade-actions.md): for horizontal slats of
width w and spacing s, direct sun at profile angle e is just blocked at the
cut-off angle

    beta = arcsin((s / w) * cos e) - e      (from horizontal, degrees)

High sun gives beta <= 0 (horizontal slats suffice). If (s/w)*cos e > 1,
even closed slats can't block it: close fully.

Lift that follows the open limit: the open-limit sensor says how much of
the glass, from the bottom, may stay uncovered (100 = nothing to cover).
HA covers use 100 = open.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
import math

# Default calibration: tilt 100 % = slats horizontal, 0 % = closed at 75 deg.
DEFAULT_CALIBRATION: tuple[tuple[float, float], ...] = ((0.0, 100.0), (75.0, 0.0))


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


def block_sun_tilt(
    profile: float,
    width: float,
    spacing: float,
    calibration: Sequence[tuple[float, float]],
    margin: float = 5.0,
    min_angle: float | None = None,
) -> TiltResult:
    """The tilt % that blocks direct sun at this profile angle."""
    closed_angle = calibration[-1][0]
    cutoff = cutoff_angle(profile, width, spacing)
    if cutoff is None:
        angle = closed_angle
    else:
        angle = max(cutoff + margin, 0.0)
        if min_angle is not None:
            angle = max(angle, min_angle)
        angle = min(angle, closed_angle)
    return TiltResult(round(angle_to_tilt(angle, calibration)), cutoff, angle)


def should_retilt(
    current: int | None,
    new: int,
    last_at: datetime | None,
    now: datetime,
    min_change: float = 5,
    min_interval: timedelta = timedelta(minutes=10),
) -> bool:
    """Whether to send a new tilt: it changed by at least min_change, and
    the last re-tilt was at least min_interval ago."""
    if current is None:
        return True
    if abs(new - current) < min_change:
        return False
    return last_at is None or now - last_at >= min_interval


def open_limit_to_position(
    limit: float, glass_top: float | None = None, glass_bottom: float | None = None
) -> int:
    """The cover position (100 = open) for an open limit in %.

    Without calibration the blind's travel matches the glass, so position =
    open limit. With the positions at which the blind's bottom edge is at
    the top and the bottom of the glass, linear between them. 100 % always
    opens fully.
    """
    limit = min(max(limit, 0.0), 100.0)
    if limit >= 100:
        return 100
    if glass_top is None or glass_bottom is None:
        return round(limit)
    return round(glass_bottom + (glass_top - glass_bottom) * limit / 100)


@dataclass
class LiftFollower:
    """The lift position that follows the open limit, without moving back
    and forth.

    Lowering happens at once (the sun must never get too deep). Raising
    waits until the higher position has been asked for raise_delay, and at
    least min_interval since the last move. Changes smaller than min_change
    are ignored (except to 100: fully open).
    """

    raise_delay: timedelta = timedelta(minutes=10)
    min_change: float = 5
    min_interval: timedelta = timedelta(minutes=10)
    position: int | None = None  # the last position sent
    moved_at: datetime | None = None
    higher_since: datetime | None = None

    def update(self, now: datetime, wanted: int | None) -> int | None:
        """The position to send now, or None (keep the current one).

        wanted None: the sensor is unknown, keep the position.
        """
        if wanted is None:
            self.higher_since = None
            return None
        if self.position is None:
            return self._move(now, wanted)
        if wanted < self.position:
            self.higher_since = None
            if self.position - wanted >= self.min_change:
                return self._move(now, wanted)
            return None
        if wanted == self.position or (
            wanted - self.position < self.min_change and wanted < 100
        ):
            self.higher_since = None
            return None
        if self.higher_since is None:
            self.higher_since = now
        if now - self.higher_since < self.raise_delay:
            return None
        if self.moved_at is not None and now - self.moved_at < self.min_interval:
            return None
        return self._move(now, wanted)

    def _move(self, now: datetime, position: int) -> int:
        self.position, self.moved_at, self.higher_since = position, now, None
        return position

    def next_check(self) -> datetime | None:
        """When a pending raise may become due."""
        if self.higher_since is None:
            return None
        due = self.higher_since + self.raise_delay
        if self.moved_at is not None:
            due = max(due, self.moved_at + self.min_interval)
        return due
