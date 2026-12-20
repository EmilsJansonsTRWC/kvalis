"""Pure scheduling algorithm (no Django, no database).

The scheduler assigns every activity the time at which the largest number of
interested people can attend, planning the most urgent activities first and
never putting one person into two activities at the same time.
"""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from availability.intervals import (
    Interval,
    intersect_intervals,
    merge_intervals,
    subtract_interval,
)

# Sort key for activities without a deadline: they are planned last.
NO_DEADLINE = datetime.max.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class ActivityRequest:
    """An activity that has to be scheduled."""

    id: int
    duration: timedelta
    participants: frozenset  # ids of interested users
    min_participants: int  # how many attendees are enough to hold the activity
    deadline: datetime | None = None  # the activity must end before this moment
    required: frozenset = frozenset()  # users who must attend (the organizer)
    allowed: tuple | None = None  # allowed daily windows as intervals, None = any time


@dataclass(frozen=True)
class Assignment:
    """The time the scheduler assigned to an activity."""

    activity_id: int
    start: datetime
    end: datetime
    participants: frozenset  # users who can attend at this time


def find_best_slot(
    participants,
    duration: timedelta,
    availability: dict,
    until=None,
    allowed=None,
    required=frozenset(),
):
    """Find the start time at which the most participants can attend.

    A participant can attend if one of his free intervals [a, b) contains the
    whole activity, i.e. the start s lies in [a, b - duration]. The function
    sweeps over these start ranges and finds the point covered by most users.

    until: the activity must end before this moment (deadline).
    allowed: optional list of intervals (daily windows) the activity must fit in.
    required: users who must attend; points where one of them is missing are
        ignored. Among equally good points the earliest one wins.

    Returns (start, frozenset of attendees) or None.
    """
    required = frozenset(required) & frozenset(participants)
    events = []
    for user in participants:
        slots = availability.get(user, [])
        if allowed is not None:
            slots = intersect_intervals(slots, list(allowed))
        for start, end in slots:
            if until is not None:
                end = min(end, until)
            if end - start >= duration:
                events.append((start, 0, user))  # range of valid starts opens
                events.append((end - duration, 1, user))  # and closes
    # At the same moment openings are handled before closings (closed ranges).
    events.sort(key=lambda event: (event[0], event[1]))

    active: Counter = Counter()
    best_count = 0
    best = None
    for moment, kind, user in events:
        if kind == 0:
            active[user] += 1
            # Strictly greater keeps the earliest of equally good moments.
            if len(active) > best_count and required.issubset(active):
                best_count = len(active)
                best = (moment, frozenset(active))
        else:
            active[user] -= 1
            if active[user] == 0:
                del active[user]
    return best


def best_slot(request: ActivityRequest, availability: dict):
    """Best slot for a request or None if the minimum attendance is not reached.

    Returns (start, end, attendees).
    """
    found = find_best_slot(
        request.participants,
        request.duration,
        availability,
        until=request.deadline,
        allowed=request.allowed,
        required=request.required,
    )
    if found is None or len(found[1]) < request.min_participants:
        return None
    start, attendees = found
    return start, start + request.duration, attendees


def schedule(
    requests: list[ActivityRequest],
    availability: dict,
    window: Interval,
) -> dict[int, Assignment]:
    """Distribute activities over time (greedy, urgent activities first).

    availability: user id -> list of free intervals.
    window: planning horizon (start, end).
    Returns activity id -> Assignment; activities missing from the result
    could not be scheduled.

    Order of selection: nearest deadline, earliest end, most attendees, id.
    """
    # Every user: merged free time clipped to the planning horizon.
    remaining = {
        user: intersect_intervals(merge_intervals(slots), [window])
        for user, slots in availability.items()
    }
    pending = [
        r
        for r in requests
        if r.participants and len(r.participants) >= r.min_participants
    ]
    assignments: dict[int, Assignment] = {}

    while pending:
        best = None
        for request in pending:
            slot = best_slot(request, remaining)
            if slot is None:
                continue
            start, end, attendees = slot
            key = (request.deadline or NO_DEADLINE, end, -len(attendees), request.id)
            if best is None or key < best[0]:
                best = (key, request, slot)
        if best is None:
            break

        _, request, (start, end, attendees) = best
        assignments[request.id] = Assignment(
            activity_id=request.id, start=start, end=end, participants=attendees
        )
        pending.remove(request)
        # The assigned time is no longer free for the attendees; people who do
        # not attend stay free for other activities.
        for user in attendees:
            remaining[user] = subtract_interval(remaining[user], (start, end))

    return assignments