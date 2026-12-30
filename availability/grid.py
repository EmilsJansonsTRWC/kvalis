"""Week grid helpers: half-hour cells, painting, heat map.

A week is a table of ROWS half-hour rows by DAYS day columns. A cell is
addressed by (day, row), where day 0 is Monday and row 0 is 00:00-00:30.
"""
from datetime import date, datetime, time, timedelta, timezone, tzinfo

from .intervals import Interval, merge_intervals
from .timegrid import SLOT_MINUTES

# Grid dimensions. ROWS is derived from the slot length, so changing
# SLOT_MINUTES in timegrid.py automatically changes the grid.
DAYS = 7
ROWS = 24 * 60 // SLOT_MINUTES  # 48 half-hour rows cover the whole day
Cell = tuple[int, int]  # (day, row)


def monday_of(day: date) -> date:
    """The Monday of the week that contains `day`."""
    return day - timedelta(days=day.weekday())


def parse_week(text: str | None, today: date) -> date:
    """Turn a URL parameter (YYYY-MM-DD) into the Monday of that week.

    An empty or invalid value falls back to the current week.
    """
    if text:
        try:
            return monday_of(date.fromisoformat(text))
        except ValueError:
            pass
    return monday_of(today)


def week_window(monday: date, tz: tzinfo) -> Interval:
    """Start and end of a week in UTC (the week is counted in the given zone)."""
    # The week runs from local midnight of Monday to local midnight of the next
    # Monday, then both ends are converted to UTC.
    start = datetime.combine(monday, time.min, tzinfo=tz)
    end = datetime.combine(monday + timedelta(days=DAYS), time.min, tzinfo=tz)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def row_time(row: int) -> time:
    """Start time of a row (row 0 = 00:00, row 1 = 00:30, ...)."""
    minutes = row * SLOT_MINUTES
    return time(minutes // 60, minutes % 60)


def row_label(row: int) -> str:
    """Label of a row, e.g. 36 -> '18:00'."""
    return row_time(row).strftime("%H:%M")


def cell_bounds(day: date, row: int, tz: tzinfo) -> Interval:
    """Start and end of one half-hour cell in UTC."""
    # A cell ends where the next row starts; the last row ends at midnight.
    start = datetime.combine(day, row_time(row), tzinfo=tz)
    if row == ROWS - 1:
        end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
    else:
        end = datetime.combine(day, row_time(row + 1), tzinfo=tz)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def overlap_fraction(intervals: list[Interval], start: datetime, end: datetime) -> float:
    """Share of [start, end) covered by the intervals (0.0 to 1.0).

    The intervals must be normalized (not overlapping). Times are converted to
    UTC so that the result does not depend on the time zone.
    """
    # Add up the part of every interval that lies inside the cell.
    total = (end - start).total_seconds()
    if total <= 0:
        return 0.0
    covered = 0.0
    for a, b in intervals:
        low = max(a.astimezone(timezone.utc), start)
        high = min(b.astimezone(timezone.utc), end)
        if low < high:
            covered += (high - low).total_seconds()
    return min(covered / total, 1.0)


def build_week_grid(intervals: list[Interval], monday: date, tz: tzinfo) -> list[list[float]]:
    """Coverage of every cell by the intervals: ROWS lists of DAYS fractions."""
    # Build the table row by row; every value is the covered share of one cell.
    grid = []
    for row in range(ROWS):
        grid.append(
            [
                overlap_fraction(
                    intervals, *cell_bounds(monday + timedelta(days=day), row, tz)
                )
                for day in range(DAYS)
            ]
        )
    return grid


def intervals_to_cells(intervals: list[Interval], monday: date, tz: tzinfo) -> set[Cell]:
    """Cells that are completely covered by the intervals."""
    # A partly covered cell is NOT free: the person is not free for the whole
    # half hour, so the planner must not use it.
    grid = build_week_grid(intervals, monday, tz)
    return {
        (day, row)
        for row in range(ROWS)
        for day in range(DAYS)
        if grid[row][day] >= 1.0
    }


def cells_to_intervals(cells, monday: date, tz: tzinfo) -> list[Interval]:
    """Merged intervals (UTC) covered by the painted cells of one week."""
    return merge_intervals(
        [cell_bounds(monday + timedelta(days=day), row, tz) for day, row in cells]
    )


def past_cells(monday: date, tz: tzinfo, now: datetime) -> set[Cell]:
    """Cells that already ended; they cannot be edited any more."""
    return {
        (day, row)
        for day in range(DAYS)
        for row in range(ROWS)
        if cell_bounds(monday + timedelta(days=day), row, tz)[1] <= now
    }


def parse_cells(text: str | None) -> set[Cell]:
    """Parse the posted cell list 'day:row,day:row,...'; invalid items are ignored."""
    # Read the posted text token by token; every token has the form day:row.
    cells: set[Cell] = set()
    # The text comes from the browser and must not be trusted: every token is
    # checked, and anything malformed is silently skipped.
    for token in (text or "").split(","):
        day_text, _, row_text = token.strip().partition(":")
        if day_text.isdigit() and row_text.isdigit():
            day, row = int(day_text), int(row_text)
            if 0 <= day < DAYS and 0 <= row < ROWS:
                cells.add((day, row))
    return cells


def cells_to_rules(cells) -> list[tuple[int, time, time]]:
    """Convert a painted typical week into weekly rules (weekday, start, end).

    Consecutive rows of one day become one rule; a run that reaches the end of
    the day ends at 00:00 (midnight). Each day is scanned from top to bottom
    and a gap between rows closes the current rule.
    """
    # Go through the week day by day and group consecutive rows into rules.
    rules = []
    for day in range(DAYS):
        rows = sorted(row for d, row in cells if d == day)
        start = previous = None
        for row in rows:
            if start is None:
                start = previous = row
            elif row == previous + 1:
                previous = row
            else:
                rules.append((day, row_time(start), _end_time(previous + 1)))
                start = previous = row
        if start is not None:
            rules.append((day, row_time(start), _end_time(previous + 1)))
    return rules


def _end_time(row_after: int) -> time:
    """End time of a run: the start of the row after it (00:00 after the last row)."""
    return time.min if row_after >= ROWS else row_time(row_after)


def rules_to_cells(rules) -> set[Cell]:
    """Cells covered by weekly rules (the inverse of `cells_to_rules`)."""
    # Turn every rule into the range of rows that it covers.
    cells: set[Cell] = set()
    for weekday, start, end in rules:
        first = start.hour * 2 + start.minute // SLOT_MINUTES
        last = ROWS if end == time.min else end.hour * 2 + end.minute // SLOT_MINUTES
        cells.update((weekday, row) for row in range(first, last))
    return cells


def build_heatmap(availability: dict, monday: date, tz: tzinfo) -> list[list[int]]:
    """Heat map: every cell holds the number of users free for the whole cell."""
    # Count, for every cell, how many users are free for the whole cell.
    counts = [[0] * DAYS for _ in range(ROWS)]
    for intervals in availability.values():
        grid = build_week_grid(intervals, monday, tz)
        for row in range(ROWS):
            for day in range(DAYS):
                if grid[row][day] >= 1.0:
                    counts[row][day] += 1
    return counts


def to_rows(grid: list[list], scale: float) -> list[dict]:
    """Make a grid template friendly: label, value and percentage per cell.

    `scale` is the value that corresponds to 100 % (e.g. the number of members).
    """
    # Build one row dictionary per grid row; the template only has to loop over them.
    rows = []
    for row, values in enumerate(grid):
        cells = [
            {"value": value, "percent": round(100 * value / scale) if scale else 0}
            for value in values
        ]
        rows.append(
            {"row": row, "label": row_label(row), "show_label": row % 2 == 0, "cells": cells}
        )
    return rows


def build_paint_rows(on, locked=frozenset(), past=frozenset()) -> list[dict]:
    """Rows for the painting grid with a state for each cell.

    States: "on" (painted), "off", "locked" (free because of a weekly rule,
    not editable here), "past" and "past-on" (already over, not editable).
    Past cells win over locked ones, and locked ones win over painted ones.
    """
    # Decide the state of every cell of the painting grid.
    rows = []
    for row in range(ROWS):
        cells = []
        for day in range(DAYS):
            key = (day, row)
            if key in past:
                state = "past-on" if key in on or key in locked else "past"
            elif key in locked:
                state = "locked"
            elif key in on:
                state = "on"
            else:
                state = "off"
            cells.append({"day": day, "row": row, "state": state})
        rows.append(
            {"row": row, "label": row_label(row), "show_label": row % 2 == 0, "cells": cells}
        )
    return rows
