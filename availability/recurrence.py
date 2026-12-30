"""Expansion of recurring rules (weekly rules and daily windows) into intervals."""
from datetime import datetime, time, timedelta, tzinfo

from .intervals import Interval, merge_intervals

# Rule: (weekday 0=Monday..6=Sunday, start time, end time).
# An end time of 00:00 means "until midnight at the end of the day".
Rule = tuple[int, time, time]


def expand_weekly(
    rules: list[Rule], window: Interval, tz: tzinfo
) -> list[Interval]:
    """Expand weekly rules into concrete intervals inside `window`.

    Times are interpreted in the given time zone, so daylight saving time is
    respected. A rule whose end is not after its start ends at the midnight
    that closes the day (an end time of 00:00). The result is clipped to the
    window and merged. The function walks through every calendar day of the
    window and creates an interval for each rule that matches the weekday.
    """
    # Look at every calendar day of the window and create an interval for each
    # rule whose weekday matches. An end that is not after the start means the
    # rule ends at midnight of the following day.
    window_start, window_end = window
    result: list[Interval] = []
    day = window_start.astimezone(tz).date()
    last_day = window_end.astimezone(tz).date()

    while day <= last_day:
        for weekday, start, end in rules:
            if day.weekday() != weekday:
                continue
            end_day = day + timedelta(days=1) if end <= start else day
            slot_start = max(datetime.combine(day, start, tzinfo=tz), window_start)
            slot_end = min(datetime.combine(end_day, end, tzinfo=tz), window_end)
            if slot_start < slot_end:
                result.append((slot_start, slot_end))
        day += timedelta(days=1)

    # Rules of one day may touch or overlap, so merge them into clean blocks.
    return merge_intervals(result)


def expand_daily(
    start_time: time, end_time: time, window: Interval, tz: tzinfo
) -> list[Interval]:
    """Expand a daily time window (e.g. 14:00-17:00) into concrete intervals.

    If `end_time` is not after `start_time` the window crosses midnight
    (e.g. 22:00-02:00), so each interval ends on the following day.
    The previous day is included so that a window that started yesterday and
    runs past midnight is not lost at the beginning of `window`.
    """
    # A daily window may cross midnight (22:00-02:00). The previous day is also
    # checked, so a window that began yesterday is not lost.
    if start_time == end_time:
        raise ValueError("a daily window must have a non-zero length")
    window_start, window_end = window
    day = window_start.astimezone(tz).date() - timedelta(days=1)
    last_day = window_end.astimezone(tz).date()
    crosses_midnight = end_time <= start_time
    result: list[Interval] = []
    while day <= last_day:
        start = datetime.combine(day, start_time, tzinfo=tz)
        end_day = day + timedelta(days=1) if crosses_midnight else day
        end = datetime.combine(end_day, end_time, tzinfo=tz)
        low, high = max(start, window_start), min(end, window_end)
        if low < high:
            result.append((low, high))
        day += timedelta(days=1)
    return merge_intervals(result)
