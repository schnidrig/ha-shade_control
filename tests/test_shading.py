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
    step_down,
    step_tilt,
    tilt_step_down,
    tilt_to_step,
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
    cal = [(0.0, 100.0), (75.0, 0.0)]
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
    assert should_retilt(50, 48, at(-10), T0)  # more closed: any change
    assert not should_retilt(50, 48, at(-5), T0)  # but not too soon
    assert not should_retilt(50, 50, at(-60), T0)


def test_step_down() -> None:
    assert step_down(54.9, 5) == 50
    assert step_down(55, 5) == 55
    assert step_down(55.0000000001 - 1e-10, 5) == 55
    assert step_down(2, 5) == 0
    assert step_down(100, 3) == 100  # fully open stays
    assert step_down(99.5, 3) == 99
    assert step_down(54.6, None) == 55  # no step: rounded
    assert step_down(54.6, 0) == 55


def test_safe_side_rounding() -> None:
    cal = parse_calibration(None)
    plain = block_sun_tilt(20, 68, 59, cal, margin=5)
    stepped = block_sun_tilt(20, 68, 59, cal, margin=5, step=5)
    assert stepped.tilt % 5 == 0 and stepped.tilt <= plain.tilt
    assert plain.tilt - stepped.tilt < 5
    assert stepped.angle == plain.angle  # the angle asked for, before the step
    assert block_sun_tilt(60, 68, 59, cal, step=3).tilt == 100
    assert open_limit_to_position(47.9, step=5) == 45
    assert open_limit_to_position(100, step=3) == 100
    assert open_limit_to_position(50, glass_top=80, glass_bottom=10, step=10) == 40


def test_open_limit_to_position() -> None:
    assert open_limit_to_position(40) == 40
    assert open_limit_to_position(100) == 100
    assert open_limit_to_position(150) == 100
    assert open_limit_to_position(-5) == 0
    assert open_limit_to_position(50, glass_top=80, glass_bottom=10) == 45
    assert open_limit_to_position(0, glass_top=80, glass_bottom=10) == 10
    assert open_limit_to_position(100, glass_top=80, glass_bottom=10) == 100


def test_lift_follower() -> None:
    f = LiftFollower(min_change=5, min_interval=timedelta(minutes=10))
    assert f.update(T0, 50) == 50
    assert f.update(at(1), 40) is None  # lower: waits for the interval too
    assert f.next_check() == at(10)
    assert f.update(at(10), 40) == 40
    assert f.update(at(21), 42) is None  # change too small
    assert f.next_check() is None
    assert f.update(at(22), 60) == 60  # raise: no extra delay
    assert f.update(at(23), 70) is None
    assert f.update(at(24), 62) is None  # back within min_change: nothing waits
    assert f.next_check() is None
    assert f.update(at(25), None) is None  # unknown keeps
    assert f.update(at(40), 100) == 100  # fully open
    assert f.update(at(51), 97) == 97  # lower: any change (the safe side)
    assert f.update(at(62), 100) == 100  # to fully open, though under 5 %
    assert f.update(at(73), 95) == 95
    assert f.update(at(84), 98) is None  # higher, under 5 %


def test_block_sun_beyond_horizontal() -> None:
    """Slats that open beyond horizontal (a negative angle in the
    calibration) open that far for high sun, unless the minimum angle
    stops them."""
    cal = parse_calibration([[-2, 100], [15, 75], [90, 0]])
    high = block_sun_tilt(60, 68, 59, cal, margin=5)
    assert high.angle == -2 and high.tilt == 100
    flat = block_sun_tilt(60, 68, 59, cal, margin=5, min_angle=0)
    assert flat.angle == 0 and flat.tilt == 97


def test_tilt_steps_grid() -> None:
    """Every step's whole % is read back as that step by a controller that
    sends round(closed % x N / 100) steps, and stays on it."""
    for n in range(1, 51):
        for k in range(n + 1):
            tilt = step_tilt(k, n)
            assert round((100 - tilt) * n / 100) == k
            assert tilt_step_down(tilt, n) == tilt
            assert tilt_to_step(tilt, n) == tilt


def test_tilt_step_down_safe_side() -> None:
    # 13 steps: 100, 92, 85, 77, 69, 62, 54, 46, 38, 31, 23, 15, 8, 0
    assert tilt_step_down(35, 13) == 31
    assert tilt_step_down(40, 13) == 38
    assert tilt_step_down(7, 13) == 0
    assert tilt_step_down(100, 13) == 100
    assert tilt_step_down(99, 13) == 92
    for n in (3, 8, 13, 20):
        for tilt in range(100):
            stepped = tilt_step_down(tilt, n)
            real = 100 - 100 * round((100 - stepped) * n / 100) / n
            assert real <= tilt + 0.5, (n, tilt)


def test_tilt_to_step_nearest() -> None:
    assert tilt_to_step(50, 13) == 46
    assert tilt_to_step(45, 13) == 46
    assert tilt_to_step(41, 13) == 38
    assert tilt_to_step(50, None) == 50
    assert tilt_to_step(50.4, 0) == 50


def test_block_sun_in_steps() -> None:
    result = block_sun_tilt(10, 68, 59, DEFAULT_CALIBRATION, 5, None, 5, 13)
    assert (result.tilt, result.steps_closed) == (23, 10)
    assert (
        block_sun_tilt(10, 68, 59, DEFAULT_CALIBRATION, 5, None, 5).steps_closed is None
    )


def test_should_retilt_in_steps() -> None:
    # 23 and 25 are both step 10 of 13: no re-tilt, whatever the change
    assert not should_retilt(23, 25, None, T0, 1, tilt_steps=13)
    assert should_retilt(23, 31, None, T0, 5, tilt_steps=13)
    assert should_retilt(31, 23, None, T0, 5, tilt_steps=13)
    # Off-grid current tilt (after a restart): judged by its step
    assert not should_retilt(30, 31, None, T0, 1, tilt_steps=13)


def test_step_up_for_awnings() -> None:
    """An awning's safe side is further out."""
    from custom_components.shade_control.shading import step_up

    assert step_up(0, 5) == 0
    assert step_up(0.1, 5) == 5
    assert step_up(41, 5) == 45
    assert step_up(45, 5) == 45
    assert step_up(99, 5) == 100
    assert step_up(37.4, None) == 37


def test_follower_for_an_awning() -> None:
    """Out at any change, in only by the minimum change or fully in."""
    from datetime import UTC, datetime, timedelta

    from custom_components.shade_control.shading import LiftFollower

    now = datetime(2026, 7, 1, 12, tzinfo=UTC)
    follower = LiftFollower(min_change=10, min_interval=timedelta(0), safe_up=True)
    assert follower.update(now, 40) == 40
    assert follower.update(now, 45) == 45  # out: any change
    assert follower.update(now, 40) is None  # in by less than 10
    assert follower.update(now, 30) == 30
    assert follower.update(now, 25) is None
    assert follower.update(now, 0) == 0  # fully in: always
