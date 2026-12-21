"""Personal calendar grid: free time and planned events in one week table."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo

from availability.grid import (
    DAYS,
    ROWS,
    cell_bounds,
    intervals_to_cells,
    row_label,
)
from availability.intervals import Interval


@dataclass(frozen=True)
class PlannedEvent:
    """An event shown in the calendar."""

    event_id: int
    title: str
    group: str
    status: str  # activity status: "scheduled" or "confirmed"
    start: datetime
    end: datetime


def build_calendar_week(
    free: list[Interval], events: list[PlannedEvent], monday: date, tz: tzinfo
) -> list[dict]:
    """Build the calendar table of one week.

    Every cell has a state: "event" (an activity takes place), "free" (the user
    marked the time as free) or "busy" (not marked). `first` is True for the
    first cell of an event in a column, where the title is printed. `conflict`
    is True if more than one event takes place in the cell.
    """
    free_cells = intervals_to_cells(free, monday, tz)
    previous_event = [None] * DAYS
    rows = []
    for row in range(ROWS):
        cells = []
        for day in range(DAYS):
            start, end = cell_bounds(monday + timedelta(days=day), row, tz)
            overlapping = [e for e in events if e.start < end and e.end > start]
            event = overlapping[0] if overlapping else None
            event_id = event.event_id if event else None
            if event is not None:
                state = "event"
            elif (day, row) in free_cells:
                state = "free"
            else:
                state = "busy"
            cells.append(
                {
                    "state": state,
                    "event": event,
                    "first": event is not None and previous_event[day] != event_id,
                    "conflict": len(overlapping) > 1,
                }
            )
            previous_event[day] = event_id
        rows.append(
            {"row": row, "label": row_label(row), "show_label": row % 2 == 0, "cells": cells}
        )
    return rows