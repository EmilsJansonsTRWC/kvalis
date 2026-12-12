from datetime import date, datetime, time, timedelta, timezone, tzinfo

from .intervals import Interval

FIRST_HOUR = 6   # režģa pirmā rinda: 06:00-07:00
LAST_HOUR = 24   # režģis beidzas pusnaktī (pēdējā rinda: 23:00-24:00)
DAYS = 7


def monday_of(day: date) -> date:
    """Nedēļas pirmdiena, kurā ietilpst norādītā diena."""
    return day - timedelta(days=day.weekday())


def parse_week(text: str | None, today: date) -> date:
    """URL parametru (GGGG-MM-DD) pārvērš par nedēļas pirmdienu.

    Nederīgas vai tukšas vērtības gadījumā tiek ņemta šodienas nedēļa.
    """
    if text:
        try:
            return monday_of(date.fromisoformat(text))
        except ValueError:
            pass
    return monday_of(today)


def week_window(monday: date, tz: tzinfo) -> Interval:
    """Nedēļas sākums un beigas UTC laikā (nedēļa tiek skaitīta norādītajā joslā)."""
    start = datetime.combine(monday, time.min, tzinfo=tz)
    end = datetime.combine(monday + timedelta(days=DAYS), time.min, tzinfo=tz)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def cell_bounds(day: date, hour: int, tz: tzinfo) -> Interval:
    """Vienas stundas šūnas robežas UTC laikā (hour ir no 0 līdz 23)."""
    start = datetime.combine(day, time(hour), tzinfo=tz)
    next_day = day + timedelta(days=1) if hour == 23 else day
    end = datetime.combine(next_day, time((hour + 1) % 24), tzinfo=tz)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def overlap_fraction(intervals: list[Interval], start: datetime, end: datetime) -> float:
    """Cik liela daļa no [start, end) ir pārklāta ar intervāliem (no 0.0 līdz 1.0).

    Intervāliem jābūt normalizētiem (nepārklājas). Laiki tiek pārvērsti UTC,
    lai atņemšana nebūtu atkarīga no laika joslas.
    """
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


def build_week_grid(
    intervals: list[Interval],
    monday: date,
    tz: tzinfo,
    first_hour: int = FIRST_HOUR,
    last_hour: int = LAST_HOUR,
) -> list[list[float]]:
    """Nedēļas režģis: rindas ir stundas, kolonnas ir dienas (pirmdiena...svētdiena).

    Katra šūna ir pārklājuma daļa no 0.0 (nav brīvs) līdz 1.0 (brīvs visu stundu).
    """
    grid = []
    for hour in range(first_hour, last_hour):
        row = []
        for offset in range(DAYS):
            start, end = cell_bounds(monday + timedelta(days=offset), hour, tz)
            row.append(overlap_fraction(intervals, start, end))
        grid.append(row)
    return grid


def build_heatmap(
    availability: dict,
    monday: date,
    tz: tzinfo,
    first_hour: int = FIRST_HOUR,
    last_hour: int = LAST_HOUR,
) -> list[list[int]]:
    """Siltumkarte: katrā šūnā ir to lietotāju skaits, kuri ir brīvi visu stundu."""
    counts = [[0] * DAYS for _ in range(first_hour, last_hour)]
    for intervals in availability.values():
        grid = build_week_grid(intervals, monday, tz, first_hour, last_hour)
        for r, row in enumerate(grid):
            for c, value in enumerate(row):
                if value >= 1.0:
                    counts[r][c] += 1
    return counts


def to_rows(grid: list[list], scale: float, first_hour: int = FIRST_HOUR) -> list[dict]:
    """Pārvērš režģi veidnei piemērotā formā: stundas nosaukums, vērtība un procenti.

    scale ir vērtība, kas atbilst 100% (piem., dalībnieku skaits).
    """
    rows = []
    for offset, row in enumerate(grid):
        cells = [
            {"value": value, "percent": round(100 * value / scale) if scale else 0}
            for value in row
        ]
        rows.append({"label": f"{first_hour + offset:02d}:00", "cells": cells})
    return rows