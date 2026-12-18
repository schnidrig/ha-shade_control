"""Manual override: telling our own cover changes from others', and when
an override ends (docs/manual-override.md, docs/internals.md).

shade_control records each command it sends: the context it used, the
time, the action and the expected end state. A cover change in one of our
contexts is ours. So is a change without our context (some controllers
update state and position on their own timer while the blind moves) within the
travel time after our command, heading towards its end state. Everything
else is manual: a dashboard tap or voice (a user context), another
automation (a parent context), or a remote press that the cover reports.

A manual change starts an override only once the cover is at least
min_move % in position, or min_tilt % in tilt, away from where it was last
left: where our own command took it, or where the last counted move did.
Smaller nudges add up until they reach it. This is judged once per hand
move, when it ends: MOVE_QUIET without a manual change, from where it
began to where the cover stopped. A blind's slats turn fully whenever it
lifts, so the tilt counts only if the position moved less than
SLAT_MOVE_LIFT % in that hand move: a lift counts by its position alone.

Pure logic: blind.py hands it the states and contexts.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta
from typing import Any

from .const import END_MINUTES, END_TARGET_CHANGE, END_TIME

MOVING = ("opening", "closing")
CAUSE_USER = "user"
CAUSE_AUTOMATION = "automation"
CAUSE_REMOTE = "remote"
# A hand move ends after this long without a manual change: a remote's
# wheel often stops off the mark, and the correction is the same move.
MOVE_QUIET = timedelta(seconds=5)
# A hand move that changes the position by less than this is a slat move:
# turning the slats can shift the reported position a little.
SLAT_MOVE_LIFT = 3

# What a hand move led to, strongest first: a move that passes through
# several (a nudge that grows into an override) keeps the strongest.
MOVE_HOLD_ENDED = "hold_ended"  # raised: a keep-until-raised row ended
MOVE_OVERRIDE_STARTED = "override_started"
MOVE_DURING_HOLD = "during_hold"  # target hold: no override needed
MOVE_OVERRIDE_ON = "override_on"  # an override was already on
MOVE_MODE_MANUAL = "mode_manual"
MOVE_PROTECTED = "protected"
MOVE_IGNORED = "ignored"  # manual moves set to be ignored
MOVE_TEST = "test"  # during an executed test
MOVE_BELOW_MINIMUM = "below_minimum"
MOVE_OUTCOMES = (
    MOVE_HOLD_ENDED,
    MOVE_OVERRIDE_STARTED,
    MOVE_DURING_HOLD,
    MOVE_OVERRIDE_ON,
    MOVE_MODE_MANUAL,
    MOVE_PROTECTED,
    MOVE_IGNORED,
    MOVE_TEST,
    MOVE_BELOW_MINIMUM,
)


@dataclass(frozen=True)
class CoverSnapshot:
    """What matters of a cover state for override detection."""

    state: str
    position: int | None = None
    tilt: int | None = None


@dataclass
class OwnCommand:
    """A command shade_control sent to a cover.

    expected: "open" or "closed" (heading), "position" (towards position),
    "tilt" or "any" (favourite position: no known end state). cause: set for
    a paced cover's command (a person's or an automation's): the changes it
    causes are manual moves with this cause, not ours. moved, arrived: the
    cover moved for it, then stopped at its end (see OverrideTracker.follow).
    """

    context_id: str
    at: datetime
    expected: str
    position: int | None = None
    tilt: int | None = None
    cause: str | None = None
    moved: bool = False
    arrived: bool = False

    def at_end(self, snapshot: CoverSnapshot) -> bool:
        """Whether the cover stands where this command sends it."""
        if snapshot.state in MOVING:
            return False
        match self.expected:
            # The slats too: some covers report the end position first
            case "open":
                return (
                    snapshot.state == "open"
                    and snapshot.position in (None, 100)
                    and snapshot.tilt in (None, 100)
                )
            case "closed":
                return (
                    snapshot.state == "closed"
                    and snapshot.position in (None, 0)
                    and snapshot.tilt in (None, 0)
                )
            case "position":
                return self.position is not None and snapshot.position == self.position
            case "tilt":
                return self.tilt is not None and snapshot.tilt == self.tilt
        return False


def _towards(old: int | None, new: int | None, goal: int | None) -> bool:
    if old is None or new is None or goal is None:
        return True
    return abs(new - goal) <= abs(old - goal)


@dataclass
class OverrideTracker:
    """The own-command log and the override state of one blind."""

    travel_time: timedelta = timedelta(seconds=120)
    min_move: int = 15  # position %
    min_tilt: int = 50  # tilt %
    # Where the cover was last left (own command, counted move, back from
    # unavailable): manual moves are measured from here. None: not known yet.
    anchor: CoverSnapshot | None = None
    commands: deque[OwnCommand] = field(default_factory=lambda: deque(maxlen=8))
    active: bool = False
    since: datetime | None = None
    until: datetime | None = None  # None while active: until the target changes
    end_mode: str = END_TARGET_CHANGE
    start_target: str | None = None
    cause: str | None = None
    # The hand move that started it, once it came to rest (MoveRecorder)
    move: dict[str, Any] | None = None

    def record(self, command: OwnCommand) -> None:
        """Remember a command we sent."""
        self.commands.append(command)

    def is_own(
        self,
        context_id: str | None,
        parent_id: str | None,
        now: datetime,
        old: CoverSnapshot,
        new: CoverSnapshot,
        user_id: str | None = None,
    ) -> bool:
        """Whether a cover change was caused by one of our commands."""
        found = self.sent_command(context_id, parent_id, now, old, new, user_id)
        return found is not None

    def sent_command(
        self,
        context_id: str | None,
        parent_id: str | None,
        now: datetime,
        old: CoverSnapshot,
        new: CoverSnapshot,
        user_id: str | None = None,
    ) -> OwnCommand | None:
        """The command we sent that caused a cover change, if any.

        A change in a user's or another automation's context is never ours;
        only changes without one (a cover updating itself while it moves)
        are judged by the travel window.
        """
        for command in reversed(self.commands):
            if command.context_id in (context_id, parent_id):
                return command
        if user_id is not None or parent_id is not None or not self.commands:
            return None
        last = self.commands[-1]
        # Once the cover has stopped where the command sent it, later
        # changes aren't the command's
        if last.arrived or now - last.at > self.travel_time:
            return None
        match last.expected:
            # A position or tilt going the other way isn't ours, whatever
            # the state (slats closing after an open stay "open" at the
            # same position)
            case "open":
                heading = (
                    not _falling(old, new)
                    and not _tilt_falling(old, new)
                    and (new.state in ("opening", "open") or _rising(old, new))
                )
            case "closed":
                heading = (
                    not _rising(old, new)
                    and not _tilt_rising(old, new)
                    and (new.state in ("closing", "closed") or _falling(old, new))
                )
            case "position":
                heading = _towards(old.position, new.position, last.position)
            case _:  # tilt, favourite: any change during the travel time
                heading = True
        return last if heading else None

    def follow(self, command: OwnCommand, new: CoverSnapshot) -> None:
        """A cover change the command caused: once the cover has moved for
        it and then stopped at its end, the command is done (a cover that
        was already there keeps the travel time)."""
        if new.state in MOVING:
            command.moved = True
        elif command.moved and command.at_end(new):
            command.arrived = True

    def moved_enough(
        self,
        old: CoverSnapshot,
        new: CoverSnapshot,
        origin: CoverSnapshot | None = None,
    ) -> bool:
        """Whether a manual change (old to new) takes the cover at least
        min_move in position or min_tilt in tilt away from where it was left;
        if so, it's left at new. origin: where the hand move started. The
        tilt counts only at rest, and only if the move was a slat move
        (see slat_move); slats turned by a lift that doesn't count are
        measured from there."""
        if self.anchor is None:
            self.anchor = old
        slats = slat_move(origin or old, new)
        if not moved_far(
            self.anchor, new, self.min_move, self.min_tilt if slats else None
        ):
            if new.state not in MOVING and not slats:
                # Slats turned by a lift: measured from where it left them
                self.anchor = replace(self.anchor, tilt=new.tilt)
            return False
        self.anchor = new
        return True

    def start(
        self,
        now: datetime,
        target: str,
        cause: str,
        end_mode: str,
        minutes: float,
        time_of_day: time,
        local_now: datetime,
    ) -> None:
        """Start an override (target: the target without the override row)."""
        self.active, self.since, self.cause = True, now, cause
        self.start_target, self.end_mode = target, end_mode
        self.until = None
        if end_mode == END_MINUTES:
            self.until = now + timedelta(minutes=minutes)
        elif end_mode == END_TIME:
            self.until = next_time_of_day(local_now, time_of_day)

    def due(self, now: datetime, target: str) -> bool:
        """Whether an active override ends now (target: the target as if
        the override row weren't there)."""
        if not self.active:
            return False
        if self.end_mode == END_TARGET_CHANGE:
            return target != self.start_target
        return self.until is not None and now >= self.until

    def end(self) -> None:
        """End the override."""
        self.active, self.since, self.until = False, None, None
        self.start_target, self.cause, self.move = None, None, None

    def as_dict(self) -> dict[str, Any] | None:
        """For the store (restored after a restart)."""
        if not self.active:
            return None
        return {
            "since": self.since.isoformat() if self.since else None,
            "until": self.until.isoformat() if self.until else None,
            "end_mode": self.end_mode,
            "start_target": self.start_target,
            "cause": self.cause,
            "move": self.move,
        }

    def restore(self, data: dict[str, Any] | None) -> None:
        """Restore an override saved by as_dict."""
        if not data:
            return
        self.active = True
        self.since = _parse(data.get("since"))
        self.until = _parse(data.get("until"))
        self.end_mode = data.get("end_mode", END_TARGET_CHANGE)
        self.start_target = data.get("start_target")
        self.cause = data.get("cause")
        self.move = data.get("move")


def _rising(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    return (
        old.position is not None
        and new.position is not None
        and new.position > old.position
    )


def _tilt_rising(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    return old.tilt is not None and new.tilt is not None and new.tilt > old.tilt


def _tilt_falling(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    return old.tilt is not None and new.tilt is not None and new.tilt < old.tilt


def _falling(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    return (
        old.position is not None
        and new.position is not None
        and new.position < old.position
    )


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def next_time_of_day(local_now: datetime, at: time) -> datetime:
    """The next time the local clock shows `at` (aware datetime)."""
    candidate = local_now.replace(
        hour=at.hour, minute=at.minute, second=at.second, microsecond=0
    )
    if candidate <= local_now:
        candidate += timedelta(days=1)
    return candidate


def cause_of(user_id: str | None, parent_id: str | None) -> str:
    """Who moved the cover: a user, another automation, or a remote."""
    if user_id:
        return CAUSE_USER
    if parent_id:
        return CAUSE_AUTOMATION
    return CAUSE_REMOTE


def slat_move(origin: CoverSnapshot, new: CoverSnapshot) -> bool:
    """Whether a hand move from origin, now at new, may count by its tilt:
    the cover has stopped, and its position moved less than SLAT_MOVE_LIFT
    (or isn't known). While a blind lifts, its slats turn fully first."""
    if new.state in MOVING:
        return False
    if origin.position is None or new.position is None:
        return True
    return abs(new.position - origin.position) < SLAT_MOVE_LIFT


def moved_far(
    old: CoverSnapshot, new: CoverSnapshot, min_move: int, min_tilt: int | None
) -> bool:
    """Whether the cover moved at least min_move % in position or min_tilt %
    in tilt (None: the tilt doesn't count). A cover without either: when it
    ends up open or closed after being in the other state (or moving)."""
    known = False
    for a, b, least in (
        (old.position, new.position, min_move),
        (old.tilt, new.tilt, min_tilt),
    ):
        if a is None or b is None or least is None:
            continue
        known = True
        if a != b and abs(b - a) >= least:
            return True
    if known:
        return False
    return new.state not in MOVING and new.state != old.state


def raised(old: CoverSnapshot, new: CoverSnapshot, min_move: int) -> bool:
    """Whether the cover went up (towards open) by at least min_move %
    from old. Without a position: it ended up open after closed. The tilt
    doesn't count."""
    if old.position is not None and new.position is not None:
        return new.position > old.position and new.position - old.position >= min_move
    return old.state == "closed" and new.state == "open"


def changed(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    """Whether the state or position changed (other attributes don't count)."""
    return (old.state, old.position, old.tilt) != (new.state, new.position, new.tilt)


@dataclass
class HandMove:
    """One move by hand, from where the cover was at rest to where it
    stopped: all manual changes until none came for MOVE_QUIET (a remote
    press comes as many state changes, a correction follows the wheel).
    by_command: through a paced cover. final, stopped: where and when the
    cover last stood still. latched: a latch held the blind when it began."""

    start: datetime
    cause: str
    origin: CoverSnapshot
    outcome: str | None = None
    sent_back: bool = False
    by_command: bool = False
    latched: bool = False
    final: CoverSnapshot | None = None
    stopped: datetime | None = None

    def note(self, outcome: str | None) -> None:
        """What one change of the move led to; the strongest stays."""
        if outcome is None:
            return
        if self.outcome is None or MOVE_OUTCOMES.index(outcome) < MOVE_OUTCOMES.index(
            self.outcome
        ):
            self.outcome = outcome


@dataclass
class MoveRecorder:
    """The hand moves of one cover: the one going on and the last one."""

    rest: CoverSnapshot | None = None  # where the cover last stood still
    current: HandMove | None = None
    last: dict[str, Any] | None = None  # the last finished move, for the sensor

    def reset(self, rest: CoverSnapshot | None) -> None:
        """The cover is back (or gone): no move going on."""
        self.rest, self.current = rest, None

    def begin(self, now: datetime, cause: str, before: CoverSnapshot) -> HandMove:
        """A manual change: the move it belongs to (a new one if none is
        going on)."""
        if self.current is None:
            self.current = HandMove(now, cause, self.rest or before)
        return self.current

    def change(self, now: datetime, snapshot: CoverSnapshot) -> bool:
        """A cover change (anyone's, after begin for a manual one). Whether
        the cover stands still now."""
        if snapshot.state in MOVING:
            return False
        if self.current is None:
            self.rest = snapshot
        else:
            self.current.final, self.current.stopped = snapshot, now
        return True

    def finish(self) -> HandMove | None:
        """The move going on ends (quiet for MOVE_QUIET): recorded as the
        last one if it changed the cover. The finished move, if any."""
        move, self.current = self.current, None
        if move is None or move.final is None:
            return None
        self.rest = move.final
        if not changed(move.origin, move.final):
            return None
        self.last = {
            "start": move.start.isoformat(),
            "end": (move.stopped or move.start).isoformat(),
            "cause": move.cause,
            "from": _snapshot_dict(move.origin),
            "to": _snapshot_dict(move.final),
            "outcome": move.outcome or MOVE_BELOW_MINIMUM,
            "sent_back": move.sent_back,
        }
        return move


def _snapshot_dict(snapshot: CoverSnapshot) -> dict[str, Any]:
    return {
        "state": snapshot.state,
        "position": snapshot.position,
        "tilt": snapshot.tilt,
    }
