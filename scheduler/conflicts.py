"""Detection of overlapping events in a user's calendar."""
from .calendar_grid import PlannedEvent


def find_conflicts(events: list[PlannedEvent]) -> list[tuple[PlannedEvent, PlannedEvent]]:
    """Pairs of events that overlap in time.

    Events that merely touch (one ends when the other starts) do not conflict.
    """
    ordered = sorted(events, key=lambda e: (e.start, e.end, e.event_id))
    conflicts = []
    for index, first in enumerate(ordered):
        for second in ordered[index + 1:]:
            if second.start >= first.end:
                break  # later events start even later, so they cannot overlap
            conflicts.append((first, second))
    return conflicts