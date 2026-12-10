"""The rule machines, highest wins, shading season and wind protection."""

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.shade_control.engine import (
    Protection,
    ProtectionState,
    RuleInput,
    RuleMachine,
    RuleState,
    ShadingSeason,
    decide,
    next_deadline,
)

T0 = datetime(2026, 7, 1, 12, 0, tzinfo=UTC)
MIN = timedelta(minutes=1)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def test_no_timing_goes_straight_to_active_and_back() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True))
    assert m.state == RuleState.ACTIVE
    m.update(T0, RuleInput(False))
    assert m.state == RuleState.INACTIVE


def test_wait_then_active() -> None:
    m = RuleMachine()
    inp = RuleInput(True, wait=5 * MIN)
    m.update(T0, inp)
    assert m.state == RuleState.ENTERING
    assert m.until == at(5)
    m.update(at(4), inp)
    assert m.state == RuleState.ENTERING
    m.update(at(5), inp)
    assert m.state == RuleState.ACTIVE


def test_wait_cancelled_when_condition_flips_back() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, wait=5 * MIN))
    m.update(at(2), RuleInput(False, wait=5 * MIN))
    assert m.state == RuleState.INACTIVE
    assert m.until is None
    m.update(at(3), RuleInput(True, wait=5 * MIN))
    assert m.until == at(8)


def test_keep_then_inactive_and_back_to_active() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, keep=15 * MIN))
    m.update(at(1), RuleInput(False, keep=15 * MIN))
    assert m.state == RuleState.LEAVING
    assert m.winning
    m.update(at(2), RuleInput(True, keep=15 * MIN))
    assert m.state == RuleState.ACTIVE
    m.update(at(3), RuleInput(False, keep=15 * MIN))
    m.update(at(18), RuleInput(False, keep=15 * MIN))
    assert m.state == RuleState.INACTIVE


@pytest.mark.parametrize("phase", ["entering", "leaving"])
def test_only_while_turning_false_acts_at_once(phase: str) -> None:
    m = RuleMachine()
    if phase == "entering":
        m.update(T0, RuleInput(True, wait=5 * MIN))
        assert m.state == RuleState.ENTERING
        m.update(at(1), RuleInput(True, wait=5 * MIN, wait_enabled=False))
        assert m.state == RuleState.ACTIVE
    else:
        m.update(T0, RuleInput(True, keep=15 * MIN))
        m.update(at(1), RuleInput(False, keep=15 * MIN))
        assert m.state == RuleState.LEAVING
        m.update(at(2), RuleInput(False, keep=15 * MIN, keep_enabled=False))
        assert m.state == RuleState.INACTIVE


def test_disabled_delays_dont_apply() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, wait=5 * MIN, wait_enabled=False))
    assert m.state == RuleState.ACTIVE
    m.update(at(1), RuleInput(False, keep=5 * MIN, keep_enabled=False))
    assert m.state == RuleState.INACTIVE


def test_immediate_skips_waits_and_keeps() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, wait=5 * MIN), immediate=True)
    assert m.state == RuleState.ACTIVE
    m.update(at(1), RuleInput(False, keep=5 * MIN), immediate=True)
    assert m.state == RuleState.INACTIVE
    # A pending wait is finished at once too
    m.update(at(2), RuleInput(True, wait=5 * MIN))
    m.update(at(2), RuleInput(True, wait=5 * MIN), immediate=True)
    assert m.state == RuleState.ACTIVE


def test_unknown_freezes_and_resumes() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, wait=5 * MIN))
    m.update(at(1), RuleInput(None, wait=5 * MIN))
    assert m.state == RuleState.ENTERING
    assert m.until is None
    m.update(at(10), RuleInput(True, wait=5 * MIN))
    assert m.state == RuleState.ENTERING
    assert m.until == at(15)


def rules(*targets: str) -> list[dict]:
    return [{"id": str(i), "target": t} for i, t in enumerate(targets)]


def test_highest_active_or_leaving_wins() -> None:
    r = rules("protected", "closed", "shade", "open")
    machines = [RuleMachine() for _ in r]
    machines[1].state = RuleState.ENTERING
    machines[2].state = RuleState.LEAVING
    machines[3].state = RuleState.ACTIVE
    d = decide(r, machines, [False, True, False, True])
    assert (d.target, d.index) == ("shade", 2)


def test_unknown_blocks_lower_rules() -> None:
    r = rules("shade", "open")
    machines = [RuleMachine(), RuleMachine(state=RuleState.ACTIVE)]
    assert decide(r, machines, [None, True]).target == "hold"
    machines[0].state = RuleState.ACTIVE
    assert decide(r, machines, [None, True]).target == "shade"


def test_skip_and_nothing_active() -> None:
    r = rules("hold", "open")
    machines = [
        RuleMachine(state=RuleState.ACTIVE),
        RuleMachine(state=RuleState.ACTIVE),
    ]
    assert (
        decide(r, machines, [True, True], skip=lambda x: x["id"] == "0").target
        == "open"
    )
    d = decide(r, [RuleMachine(), RuleMachine()], [False, False])
    assert (d.target, d.index) == ("hold", None)


def test_next_deadline() -> None:
    assert next_deadline(
        [RuleMachine(), RuleMachine(until=at(3)), RuleMachine(until=at(2))]
    ) == at(2)
    assert next_deadline([RuleMachine()]) is None


def test_shading_season_hysteresis() -> None:
    season = ShadingSeason(16, 1)
    assert season.active  # no reading yet
    assert season.update_numeric(15.5)  # within the hysteresis
    assert not season.update_numeric(14.9)
    assert not season.update_numeric(15.9)
    assert not season.update_numeric(None)  # unknown keeps
    assert season.update_numeric(16)


def test_shading_season_binary() -> None:
    season = ShadingSeason()
    assert not season.update_binary(False)
    assert not season.update_binary(None)
    assert season.update_binary(True)


def test_wind_protection() -> None:
    wind = Protection(hold_time=10 * MIN)
    assert not wind.update(T0, {"a": False, "b": None})
    assert wind.update(at(1), {"a": True, "b": False})
    assert wind.state == ProtectionState.ACTIVE
    assert wind.update(at(2), {"a": None, "b": False})  # unknown keeps "on"
    assert wind.update(at(3), {"a": False, "b": False})
    assert wind.state == ProtectionState.HOLD
    assert wind.until == at(13)
    assert wind.update(at(5), {"a": True, "b": False})  # back to windy
    assert wind.update(at(6), {"a": False, "b": False})
    assert not wind.update(at(16), {"a": False, "b": False})
    assert wind.state == ProtectionState.CALM


def test_latch_leaving_until_released() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, latch=True))
    assert m.state == RuleState.ACTIVE and not m.latched
    m.update(at(1), RuleInput(False, latch=True))
    assert m.state == RuleState.LEAVING and m.latched and m.until is None
    assert m.winning
    assert m.describe(False) == "leaving until raised by hand"
    m.update(at(600), RuleInput(False, latch=True))
    assert m.state == RuleState.LEAVING
    # Immediate (restart, re-send) doesn't drop a latch
    m.update(at(601), RuleInput(False, latch=True), immediate=True)
    assert m.state == RuleState.LEAVING
    assert m.release()
    assert m.state == RuleState.INACTIVE and not m.latched
    assert not m.release()


def test_latch_condition_back_makes_it_active_again() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, latch=True))
    m.update(at(1), RuleInput(False, latch=True))
    m.update(at(2), RuleInput(True, latch=True))
    assert m.state == RuleState.ACTIVE and not m.latched
    assert not m.release()  # only a Leaving row is latched


def test_latch_keep_time_is_the_latest_end() -> None:
    m = RuleMachine()
    inp = RuleInput(False, keep=30 * MIN, latch=True)
    m.update(T0, RuleInput(True, keep=30 * MIN, latch=True))
    m.update(at(1), inp)
    assert m.latched and m.until == at(31)
    assert "at the latest" in m.describe(False)
    m.update(at(30), inp)
    assert m.state == RuleState.LEAVING
    m.update(at(31), inp)
    assert m.state == RuleState.INACTIVE and not m.latched


def test_latch_ends_when_keep_only_while_stops() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, latch=True))
    m.update(at(1), RuleInput(False, latch=True))
    m.update(at(2), RuleInput(False, latch=True, keep_enabled=False))
    assert m.state == RuleState.INACTIVE and not m.latched
    # Not enabled when the condition ends: no latch at all
    m.update(at(3), RuleInput(True, latch=True))
    m.update(at(4), RuleInput(False, latch=True, keep_enabled=False))
    assert m.state == RuleState.INACTIVE


def test_latch_survives_an_unknown_condition() -> None:
    m = RuleMachine()
    m.update(T0, RuleInput(True, keep=30 * MIN, latch=True))
    m.update(at(1), RuleInput(False, keep=30 * MIN, latch=True))
    m.update(at(2), RuleInput(None, keep=30 * MIN, latch=True))
    assert m.latched and m.until == at(31)


def test_latch_restored() -> None:
    m = RuleMachine()
    m.restore_latch(None)
    assert m.state == RuleState.LEAVING and m.latched
    m.update(T0, RuleInput(False, latch=True), immediate=True)
    assert m.state == RuleState.LEAVING
