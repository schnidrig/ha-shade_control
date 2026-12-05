"""Tilt that blocks the sun, lift that follows the open limit."""

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.shade_control.shading import (
    DEFAULT_CALIBRATION,
    LiftFollower,
    angle_to_tilt,
    block_sun_tilt,
    cutoff_angle,
    open_limit_to_position,
    parse_calibration,
    should_retilt,
)

T0 = datetime(2026, 7, 1, 12, 0, tzinfo=UTC)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


@pytest.mark.parametrize(
    ("profile", "width", "spacing", "expected"),
    [
        (60, 80, 70, -34.0),  # high sun: horizontal slats suffice
        (10, 80, 70, 49.5),
        (0, 80, 70, 61.0),
        (0, 70, 80, None),  # spacing > width, low sun: can't be blocked
    ],
)
def test_cutoff_angle(profile, width, spacing, expected) -> None:
    result = cutoff_angle(profile, width, spacing)
    if expected is None:
        assert result is None
    else:
        assert result == pytest.approx(expected, abs=0.1)


def test_calibration_mapping() -> None:
    two = parse_calibration([[0, 100], [75, 0]])
    assert angle_to_tilt(0, two) == 100
    assert angle_to_tilt(37.5, two) == 50
    assert angle_to_tilt(90, two) == 0
    curve = parse_calibration([[75, 0], [0, 100], [30, 70]])
    assert curve == [(0, 100), (30, 70), (75, 0)]
    assert angle_to_tilt(15, curve) == 85
    assert angle_to_tilt(52.5, curve) == 35
    assert parse_calibration([[1, 2]]) == list(DEFAULT_CALIBRATION)
    assert parse_calibration("nonsense") == list(DEFAULT_CALIBRATION)


def test_block_sun_tilt() -> None:
    cal = list(DEFAULT_CALIBRATION)
    high = block_sun_tilt(60, 80, 70, cal, margin=5)
    assert high.angle == 0 and high.tilt == 100  # margin doesn't go below 0
    assert block_sun_tilt(60, 80, 70, cal, margin=5, min_angle=15).tilt == 80
    low = block_sun_tilt(10, 80, 70, cal, margin=5)
    assert low.angle == pytest.approx(54.5, abs=0.1)
    assert low.tilt == 27
    closed = block_sun_tilt(0, 70, 80, cal)
    assert closed.cutoff is None and closed.tilt == 0
    beyond = block_sun_tilt(0, 80, 79, cal, margin=20)
    assert beyond.tilt == 0  # cut-off beyond closed: closed


def test_should_retilt() -> None:
    assert should_retilt(None, 50, None, T0)
    assert not should_retilt(50, 53, at(-60), T0)  # change too small
    assert not should_retilt(50, 60, at(-5), T0)  # too soon
    assert should_retilt(50, 60, at(-10), T0)


def test_open_limit_to_position() -> None:
    assert open_limit_to_position(40) == 40
    assert open_limit_to_position(100) == 100
    assert open_limit_to_position(150) == 100
    assert open_limit_to_position(-5) == 0
    assert open_limit_to_position(50, glass_top=80, glass_bottom=10) == 45
    assert open_limit_to_position(0, glass_top=80, glass_bottom=10) == 10
    assert open_limit_to_position(100, glass_top=80, glass_bottom=10) == 100


def test_lift_follower() -> None:
    f = LiftFollower(
        raise_delay=timedelta(minutes=10),
        min_change=5,
        min_interval=timedelta(minutes=10),
    )
    assert f.update(T0, 50) == 50
    assert f.update(at(1), 40) == 40  # lower at once, even right after a move
    assert f.update(at(2), 42) is None  # change too small
    assert f.update(at(3), 60) is None  # raise waits
    assert f.next_check() == at(13)
    assert f.update(at(12), 60) is None
    assert f.update(at(13), 60) == 60
    assert f.update(at(14), None) is None  # unknown keeps
    assert f.update(at(15), 100) is None  # fully open: waits as a raise...
    assert f.update(at(25), 100) == 100  # ...but isn't held back by min_change
    assert f.update(at(26), 97) is None


def test_lift_follower_raise_waits_for_interval() -> None:
    f = LiftFollower(
        raise_delay=timedelta(minutes=2),
        min_change=5,
        min_interval=timedelta(minutes=10),
    )
    f.update(T0, 50)
    assert f.update(at(1), 70) is None
    assert f.update(at(4), 70) is None  # delay passed, interval not
    assert f.next_check() == at(10)
    assert f.update(at(10), 70) == 70
