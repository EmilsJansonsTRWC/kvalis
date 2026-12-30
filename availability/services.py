"""Business logic for availability: one-off slots, weekly rules, painted weeks."""
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from .grid import cells_to_intervals, cells_to_rules, week_window
from .intervals import intersect_intervals, merge_intervals, subtract_interval
from .models import AvailabilitySlot, RecurringAvailability
from .timegrid import SLOT_MINUTES, align_inward, floor_to_slot

MAX_REPEAT_WEEKS = 12  # how many following weeks a painted week can be copied to

# Reference date so that times of day can be merged with the interval helper.
_REF = date(2000, 1, 1)
_MIDNIGHT = time(0, 0)


class InvalidSlot(Exception):
    """The interval is not valid (wrong order, in the past or too short)."""


class InvalidRule(Exception):
    """The recurring rule is not valid."""


def _time_aligned(value: time) -> bool:
    """True if the time of day lies on a half-hour boundary."""
    return value.minute % SLOT_MINUTES == 0 and value.second == 0


def _as_datetime(value: time, is_end: bool) -> datetime:
    """Place a time of day on the reference day; an end of 00:00 is the next midnight."""
    # merge_intervals() works with datetimes, so a time of day is placed on a
    # fixed reference date. An END of 00:00 must sort after every other time
    # of that day, so it goes to the next day.
    day = _REF + timedelta(days=1) if is_end and value == _MIDNIGHT else _REF
    return datetime.combine(day, value)


@transaction.atomic
def add_slot(user, start_at: datetime, end_at: datetime, now: datetime | None = None):
    """Add a free interval and merge it with overlapping ones (FR-10 to FR-12).

    The interval is shrunk to the half-hour grid (start rounded up, end rounded
    down), so it never covers time the user did not mark. The new interval is
    merged with the user's existing intervals that overlap or touch it, and
    the old records are replaced by one merged record.
    """
    now = now or timezone.now()
    # Reject intervals that are reversed, already over or shorter than one slot.
    if end_at <= start_at:
        raise InvalidSlot("Beigu laikam jābūt vēlākam par sākuma laiku.")
    if end_at <= now:
        raise InvalidSlot("Intervāls nedrīkst būt pagātnē.")
    aligned = align_inward(start_at, end_at)
    if aligned is None:
        raise InvalidSlot("Intervālam jābūt vismaz 30 minūtes garam.")
    start_at, end_at = aligned

    # Find the user's slots that overlap or touch the new one.
    touching = list(
        AvailabilitySlot.objects.filter(
            user=user, start_at__lte=end_at, end_at__gte=start_at
        )
    )
    intervals = [(s.start_at, s.end_at) for s in touching] + [(start_at, end_at)]
    # Everything in `intervals` overlaps or touches, so it merges into exactly
    # one interval (the tuple unpacking would fail if that were not true).
    ((merged_start, merged_end),) = merge_intervals(intervals)

    # Replace the old slots with one merged slot.
    AvailabilitySlot.objects.filter(pk__in=[s.pk for s in touching]).delete()
    return AvailabilitySlot.objects.create(
        user=user, start_at=merged_start, end_at=merged_end
    )


def delete_slot(user, slot_id: int) -> bool:
    """Delete a slot of the user (FR-13); other users' slots cannot be deleted."""
    deleted, _ = AvailabilitySlot.objects.filter(pk=slot_id, user=user).delete()
    return deleted > 0


@transaction.atomic
def add_rule(user, weekday: int, start_time: time, end_time: time):
    """Add a weekly rule and merge it with overlapping rules of the same day.

    An end time of 00:00 means "until the end of the day".
    """
    # Validate the rule before it is stored.
    if weekday not in range(7):
        raise InvalidRule("Nepareiza nedēļas diena.")
    if end_time <= start_time and end_time != _MIDNIGHT:
        raise InvalidRule("Beigu laikam jābūt vēlākam par sākuma laiku.")
    if not (_time_aligned(start_time) and _time_aligned(end_time)):
        raise InvalidRule("Laikiem jābūt ar pusstundas precizitāti.")

    # Find the user's rules of the same weekday that overlap or touch the new one.
    new = (_as_datetime(start_time, False), _as_datetime(end_time, True))
    touching = [
        rule
        for rule in RecurringAvailability.objects.filter(user=user, weekday=weekday)
        if _as_datetime(rule.start_time, False) <= new[1]
        and _as_datetime(rule.end_time, True) >= new[0]
    ]
    intervals = [
        (_as_datetime(r.start_time, False), _as_datetime(r.end_time, True))
        for r in touching
    ] + [new]
    ((merged_start, merged_end),) = merge_intervals(intervals)

    # Replace the old rules with one merged rule.
    RecurringAvailability.objects.filter(pk__in=[r.pk for r in touching]).delete()
    return RecurringAvailability.objects.create(
        user=user,
        weekday=weekday,
        start_time=merged_start.time(),
        end_time=merged_end.time(),
    )


def delete_rule(user, rule_id: int) -> bool:
    """Delete a rule of the user; other users' rules cannot be deleted."""
    deleted, _ = RecurringAvailability.objects.filter(pk=rule_id, user=user).delete()
    return deleted > 0


@transaction.atomic
def set_week_availability(user, monday: date, cells, now=None, repeat_weeks: int = 0):
    """Replace the user's one-off free time of a week with the painted cells.

    cells: set of (day, row) cells that are free. Time that already passed is
    never changed. Free time outside the week is kept. With `repeat_weeks` the
    same pattern is applied to that many following weeks too.

    For each week the editable window starts at the current half hour. Slots
    that touch the window are rebuilt: the part outside the window is kept
    and the part inside is replaced by the painted cells.
    """
    now = now or timezone.now()
    tz = timezone.get_current_timezone()
    # Process the painted week (offset 0) and then each week it is copied to.
    for offset in range(repeat_weeks + 1):
        week_monday = monday + timedelta(days=7 * offset)
        week_start, week_end = week_window(week_monday, tz)
        # Editing starts at the current half hour; a week that is completely in the
        # past is skipped.
        editable_start = max(week_start, floor_to_slot(now))
        if editable_start >= week_end:
            continue
        window = (editable_start, week_end)

        # Cut the painted cells to the editable window, so past cells are ignored.
        painted = intersect_intervals(
            cells_to_intervals(cells, week_monday, tz), [window]
        )
        # Load the slots that touch the window and split off the parts outside it.
        existing = list(
            AvailabilitySlot.objects.filter(
                user=user, end_at__gte=window[0], start_at__lte=window[1]
            )
        )
        kept = []
        for slot in existing:
            kept.extend(subtract_interval([(slot.start_at, slot.end_at)], window))
        # Write back the kept parts together with the painted time.
        AvailabilitySlot.objects.filter(pk__in=[s.pk for s in existing]).delete()
        for start, end in merge_intervals(kept + painted):
            AvailabilitySlot.objects.create(user=user, start_at=start, end_at=end)


@transaction.atomic
def set_weekly_rules(user, cells) -> None:
    """Replace all weekly rules of the user with the painted typical week.

    The old rules are deleted and new ones are created from the cells in one
    transaction, so an error cannot leave the user without rules.
    """
    # Delete the old rules and create new ones from the painted cells.
    RecurringAvailability.objects.filter(user=user).delete()
    for weekday, start, end in cells_to_rules(cells):
        RecurringAvailability.objects.create(
            user=user, weekday=weekday, start_time=start, end_time=end
        )
