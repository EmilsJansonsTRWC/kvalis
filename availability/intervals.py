"""Pure functions for working with lists of time intervals.

An interval is a pair (start, end) of datetimes; `end` is exclusive, so two
intervals that only touch (one ends exactly when the next starts) do not
overlap. These helpers do not depend on Django or the database, which makes
them easy to test and reuse in the scheduler.
"""
from datetime import datetime

Interval = tuple[datetime, datetime]


def merge_intervals(intervals: list[Interval]) -> list[Interval]:
    """Merge overlapping and adjacent intervals (FR-12).

    The input may be in any order. The result is sorted by start time and
    contains no overlapping or touching intervals. The intervals are sorted
    by start, so each one only has to be compared with the last merged
    interval: if it starts before that one ends, they are joined.
    Complexity: O(n log n), dominated by the sort.
    """
    # Intervals are processed in order of their start time.
    merged: list[Interval] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            last_start, last_end = merged[-1]
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def intersect_intervals(a: list[Interval], b: list[Interval]) -> list[Interval]:
    """Intersection of two sorted lists of non-overlapping intervals.

    Uses the two-pointer technique, so it is linear: O(len(a) + len(b)).
    The common part of a pair is [latest start, earliest end); after each
    step the pointer moves in the list whose interval ends first.
    """
    result: list[Interval] = []
    i = j = 0
    while i < len(a) and j < len(b):
        # Take the overlap of the current pair, if there is one.
        start = max(a[i][0], b[j][0])
        end = min(a[i][1], b[j][1])
        if start < end:
            result.append((start, end))
        # Move on in the list whose current interval ends first.
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return result


def subtract_interval(intervals: list[Interval], cut: Interval) -> list[Interval]:
    """Remove the interval `cut` from a list of intervals.

    One interval can be split in two when `cut` lies inside it. Intervals that
    do not touch `cut` are kept unchanged.
    """
    # Check every interval against the interval that is being removed.
    cut_start, cut_end = cut
    result: list[Interval] = []
    for start, end in intervals:
        if end <= cut_start or start >= cut_end:
            result.append((start, end))
            continue
        if start < cut_start:
            result.append((start, cut_start))
        if end > cut_end:
            result.append((cut_end, end))
    return result
