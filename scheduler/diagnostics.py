"""Explains why an activity could not be scheduled."""
from dataclasses import dataclass
from datetime import datetime

from .core import ActivityRequest, find_best_slot


@dataclass(frozen=True)
class Diagnosis:
    """Explanation of a failed scheduling attempt."""

    activity_id: int
    needed: int  # minimum number of attendees
    best_attendance: int  # most people who can attend at the same time
    best_start: datetime | None  # the time with the highest attendance
    best_end: datetime | None
    attendees: frozenset  # who can attend at the best time
    absent: frozenset  # interested people who cannot attend at the best time
    no_availability: frozenset  # users without any free time in the horizon
    deadline: datetime | None = None
    organizer_blocks: bool = False  # True if the organizer is the missing person

    @property
    def shortfall(self) -> int:
        """How many attendees are missing to reach the minimum."""
        return max(self.needed - self.best_attendance, 0)


def diagnose(request: ActivityRequest, availability: dict) -> Diagnosis:
    """Explain why no time with enough attendees exists.

    The deadline, the daily window and the organizer requirement are respected.
    If no time exists only because the organizer is busy, the best time
    without the organizer is shown and `organizer_blocks` is set.
    """
    users = request.participants

    def search(required):
        return find_best_slot(
            users,
            request.duration,
            availability,
            until=request.deadline,
            allowed=request.allowed,
            required=required,
        )

    found = search(request.required)
    organizer_blocks = False
    if found is None and request.required:
        found = search(frozenset())
        organizer_blocks = found is not None

    if found is None:
        best_start, best_end, attendees = None, None, frozenset()
    else:
        best_start, attendees = found
        best_end = best_start + request.duration

    return Diagnosis(
        activity_id=request.id,
        needed=request.min_participants,
        best_attendance=len(attendees),
        best_start=best_start,
        best_end=best_end,
        attendees=attendees,
        absent=users - attendees,
        no_availability=frozenset(u for u in users if not availability.get(u)),
        deadline=request.deadline,
        organizer_blocks=organizer_blocks,
    )