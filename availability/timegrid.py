"""Half-hour time grid helpers.

All planning in the application happens on a 30-minute grid: availability,
activity durations and the start times chosen by the scheduler.
"""
from datetime import datetime, timedelta

SLOT_MINUTES = 30
SLOT = timedelta(minutes=SLOT_MINUTES)


def is_aligned(moment: datetime) -> bool:
    """True if the moment lies exactly on a half-hour boundary."""
    # A moment is on the grid if minutes are 0 or 30 and seconds are zero.
    return (
        moment.minute % SLOT_MINUTES == 0
        and moment.second == 0
        and moment.microsecond == 0
    )


def floor_to_slot(moment: datetime) -> datetime:
    """Round a moment down to the previous half-hour boundary."""
    # Drop the minutes that do not fill a whole slot (17:43 becomes 17:30).
    return moment.replace(
        minute=(moment.minute // SLOT_MINUTES) * SLOT_MINUTES,
        second=0,
        microsecond=0,
    )


def ceil_to_slot(moment: datetime) -> datetime:
    """Round a moment up to the next half-hour boundary (unchanged if aligned)."""
    # Round down first, then add one slot unless the moment was already aligned.
    floored = floor_to_slot(moment)
    return floored if floored == moment else floored + SLOT


def align_inward(start: datetime, end: datetime):
    """Shrink an interval to the half-hour grid.

    The start is rounded up and the end is rounded down, so the result never
    covers time the user did not mark. Returns None if nothing is left.
    """
    # Round the start up and the end down, so the interval can only shrink.
    new_start, new_end = ceil_to_slot(start), floor_to_slot(end)
    return (new_start, new_end) if new_start < new_end else None
