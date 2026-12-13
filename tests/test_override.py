"""Own-command log and override end conditions (pure)."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from custom_components.shade_control.override import (
    CoverSnapshot,
    OverrideTracker,
    OwnCommand,
    cause_of,
    changed,
    moved_far,
    next_time_of_day,
    raised,
)

T0 = datetime(2026, 7, 1, 12, 0, tzinfo=UTC)


def snap(state, pos=None, tilt=None):
    return CoverSnapshot(state, pos, tilt)


def test_own_context_and_travel_window() -> None:
    t = OverrideTracker(travel_time=timedelta(seconds=60))
    assert not t.is_own("x", None, T0, snap("open", 100), snap("closing", 90))
    t.record(OwnCommand("ctx", T0, "closed"))
    assert t.is_own("ctx", None, T0, snap("open", 100), snap("closed", 0))
    assert t.is_own("other", "ctx", T0, snap("open", 100), snap("closed", 0))
    later = T0 + timedelta(seconds=30)
    assert t.is_own("timer", None, later, snap("open", 100), snap("closing", 80))
    assert t.is_own("timer", None, later, snap("closing", 80), snap("closing", 60))
    assert not t.is_own("timer", None, later, snap("closing", 60), snap("opening", 70))
    too_late = T0 + timedelta(seconds=61)
    assert not t.is_own("timer", None, too_late, snap("closing", 10), snap("closed", 0))


def test_heading_for_open_position_and_favourite() -> None:
    t = OverrideTracker()
    t.record(OwnCommand("c1", T0, "open"))
    assert t.is_own("t", None, T0, snap("closed", 0), snap("opening", 10))
    assert not t.is_own("t", None, T0, snap("open", 50), snap("closing", 40))
    t.record(OwnCommand("c2", T0, "position", position=40))
    assert t.is_own("t", None, T0, snap("open", 100), snap("open", 60))
    assert not t.is_own("t", None, T0, snap("open", 40), snap("open", 80))
    t.record(OwnCommand("c3", T0, "any"))
    assert t.is_own("t", None, T0, snap("open", 40), snap("open", 80))
    # A user's or another automation's change is never ours, even then
    assert not t.is_own("t", None, T0, snap("open", 40), snap("closed", 0), user_id="u")
    assert not t.is_own("t", "auto", T0, snap("open", 40), snap("closed", 0))


def test_end_conditions() -> None:
    tz = ZoneInfo("Europe/Zurich")
    t = OverrideTracker()
    local = T0.astimezone(tz)
    t.start(T0, "shade", "user", "target_change", 60, time(7), local)
    assert t.active and t.until is None
    assert not t.due(T0, "shade")
    assert t.due(T0, "open")
    t.start(T0, "shade", "user", "minutes", 30, time(7), local)
    assert t.until == T0 + timedelta(minutes=30)
    assert not t.due(T0 + timedelta(minutes=29), "open")
    assert t.due(T0 + timedelta(minutes=30), "shade")
    t.start(T0, "shade", "remote", "time", 30, time(7), local)
    assert t.until == datetime(2026, 7, 2, 7, 0, tzinfo=tz)
    saved = t.as_dict()
    other = OverrideTracker()
    other.restore(saved)
    assert (other.active, other.until, other.cause, other.end_mode) == (
        True,
        t.until,
        "remote",
        "time",
    )
    t.end()
    assert not t.active and t.as_dict() is None
    assert not t.due(T0, "x")


def test_helpers() -> None:
    tz = ZoneInfo("Europe/Zurich")
    morning = datetime(2026, 7, 1, 6, 0, tzinfo=tz)
    assert next_time_of_day(morning, time(7)) == datetime(2026, 7, 1, 7, 0, tzinfo=tz)
    assert next_time_of_day(morning, time(6)) == datetime(2026, 7, 2, 6, 0, tzinfo=tz)
    assert cause_of("u", None) == "user"
    assert cause_of(None, "p") == "automation"
    assert cause_of(None, None) == "remote"
    assert changed(snap("open", 1), snap("open", 2))
    assert not changed(snap("open", 1, 3), snap("open", 1, 3))


def test_minimum_move() -> None:
    t = OverrideTracker(min_move=15, min_tilt=50)
    # Measured from where the cover was left; nudges add up
    assert not t.moved_enough(snap("open", 100), snap("open", 90))
    assert not t.moved_enough(snap("open", 90), snap("open", 86))
    assert t.moved_enough(snap("open", 86), snap("open", 85))
    assert t.anchor == snap("open", 85)
    # Tilt has its own threshold; a moving state alone doesn't count
    t = OverrideTracker(min_move=15, min_tilt=50)
    assert not t.moved_enough(snap("open", 85, 50), snap("closing", 85, 20))
    assert t.moved_enough(snap("open", 85, 20), snap("open", 85, 0))
    assert not moved_far(snap("open", 85, 50), snap("open", 85, 70), 15, 50)
    assert moved_far(snap("open", 85, 50), snap("open", 70, 50), 15, 50)
    # 0: every change of that value counts, not the other's
    assert moved_far(snap("open", 50, 10), snap("open", 51, 10), 0, 50)
    assert not moved_far(snap("open", 50, 10), snap("open", 50, 20), 0, 50)
    # The tilt counts only at rest, after a move of less than 3 % in position
    t = OverrideTracker(min_move=15, min_tilt=50)
    assert not t.moved_enough(snap("open", 50, 100), snap("closing", 50, 0))
    assert not t.moved_enough(
        snap("closing", 50, 0), snap("open", 45, 0), snap("open", 50, 100)
    )
    assert t.moved_enough(
        snap("open", 45, 0), snap("open", 46, 60), snap("open", 45, 0)
    )
    # (None: the tilt doesn't count)
    assert not moved_far(snap("open", 85, 0), snap("open", 85, 100), 15, None)
    # Without position or tilt: a change between open and closed counts
    assert not moved_far(snap("open"), snap("closing"), 15, 50)
    assert moved_far(snap("open"), snap("closed"), 15, 50)
    assert moved_far(snap("opening"), snap("open"), 15, 50)


def test_position_against_the_heading_isnt_ours() -> None:
    t = OverrideTracker(travel_time=timedelta(seconds=60))
    t.record(OwnCommand("c1", T0, "open"))
    later = T0 + timedelta(seconds=10)
    assert t.is_own(None, None, later, snap("open", 50), snap("open", 60))
    assert not t.is_own(None, None, later, snap("open", 60), snap("open", 55))
    t.record(OwnCommand("c2", T0, "closed"))
    assert not t.is_own(None, None, later, snap("closed", 0), snap("closed", 5))


def test_slats_against_the_command_arent_ours() -> None:
    t = OverrideTracker(travel_time=timedelta(seconds=120))
    t.record(OwnCommand("c1", T0, "open"))
    later = T0 + timedelta(seconds=30)
    # A slat step down after an open: "open" at the same position
    assert not t.is_own(
        None, None, later, snap("closing", 100, 90), snap("open", 100, 80)
    )
    assert t.is_own(None, None, later, snap("opening", 90, 0), snap("open", 100, 100))
    t.record(OwnCommand("c2", T0, "closed"))
    assert not t.is_own(None, None, later, snap("closed", 0, 0), snap("closed", 0, 30))


def test_a_command_is_done_once_the_cover_arrived() -> None:
    t = OverrideTracker(travel_time=timedelta(seconds=120))
    command = OwnCommand("c1", T0, "open")
    t.record(command)
    later = T0 + timedelta(seconds=30)
    # Already there (it never moved): the travel time stays
    t.follow(command, snap("open", 100, 100))
    assert t.is_own(None, None, later, snap("open", 90, 100), snap("opening", 95, 100))
    t.follow(command, snap("opening", 50, 0))
    t.follow(command, snap("open", 100, 0))  # the slats still turning
    assert not command.arrived
    t.follow(command, snap("open", 100, 100))
    assert command.arrived
    assert not t.is_own(
        None, None, later, snap("open", 90, 100), snap("opening", 95, 100)
    )
    # Its own context still counts
    assert t.is_own("c1", None, later, snap("open", 90, 100), snap("opening", 95, 100))


def test_raised_needs_the_minimum_move_up() -> None:
    assert raised(snap("open", 20), snap("open", 40), 15)
    assert not raised(snap("open", 20), snap("open", 30), 15)
    assert not raised(snap("open", 60), snap("open", 20), 15)  # down
    # The slats alone don't count
    assert not raised(snap("closed", 0, 0), snap("closed", 0, 100), 15)
    assert raised(snap("open", 20), snap("open", 21), 0)
    # Without a position: open after closed
    assert raised(snap("closed"), snap("open"), 15)
    assert not raised(snap("open"), snap("closed"), 15)
