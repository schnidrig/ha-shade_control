"""Manual override: telling our own cover changes from others', and when
an override ends (docs/manual-override.md).

shade_control records each command it sends: the context it used, the
time, the action and the expected end state. A cover change in one of our
contexts is ours. So is a change without our context (some controllers
update state and position on their own timer while the blind moves) within the
travel time after our command, heading towards its end state. Everything
else is manual: a dashboard tap or voice (a user context), another
automation (a parent context), or a remote press that the cover reports.

Pure logic: blind.py hands it the states and contexts.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any

from .const import END_MINUTES, END_TARGET_CHANGE, END_TIME

MOVING = ("opening", "closing")
CAUSE_USER = "user"
CAUSE_AUTOMATION = "automation"
CAUSE_REMOTE = "remote"


@dataclass(frozen=True)
class CoverSnapshot:
    """What matters of a cover state for override detection."""

    state: str
    position: int | None = None
    tilt: int | None = None


@dataclass(frozen=True)
class OwnCommand:
    """A command shade_control sent to a cover.

    expected: "open" or "closed" (heading), "position" (towards position),
    "tilt" or "any" (favourite position: no known end state).
    """

    context_id: str
    at: datetime
    expected: str
    position: int | None = None
    tilt: int | None = None


def _towards(old: int | None, new: int | None, goal: int | None) -> bool:
    if old is None or new is None or goal is None:
        return True
    return abs(new - goal) <= abs(old - goal)


@dataclass
class OverrideTracker:
    """The own-command log and the override state of one blind."""

    travel_time: timedelta = timedelta(seconds=120)
    commands: deque[OwnCommand] = field(default_factory=lambda: deque(maxlen=8))
    active: bool = False
    since: datetime | None = None
    until: datetime | None = None  # None while active: until the target changes
    end_mode: str = END_TARGET_CHANGE
    start_target: str | None = None
    cause: str | None = None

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
        """Whether a cover change was caused by one of our commands.

        A change in a user's or another automation's context is never ours;
        only changes without one (a cover updating itself while it moves)
        are judged by the travel window.
        """
        ids = {c.context_id for c in self.commands}
        if context_id in ids or (parent_id is not None and parent_id in ids):
            return True
        if user_id is not None or parent_id is not None or not self.commands:
            return False
        last = self.commands[-1]
        if now - last.at > self.travel_time:
            return False
        match last.expected:
            case "open":
                return new.state in ("opening", "open") or _rising(old, new)
            case "closed":
                return new.state in ("closing", "closed") or _falling(old, new)
            case "position":
                return _towards(old.position, new.position, last.position)
            case _:  # tilt, favourite: any change during the travel time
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
        self.start_target, self.cause = None, None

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


def _rising(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    return (
        old.position is not None
        and new.position is not None
        and new.position > old.position
    )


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


def changed(old: CoverSnapshot, new: CoverSnapshot) -> bool:
    """Whether the state or position changed (other attributes don't count)."""
    return (old.state, old.position, old.tilt) != (new.state, new.position, new.tilt)
