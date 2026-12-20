"""Business logic for availability: one-off slots and weekly rules."""
from datetime import date, datetime, time

from django.db import transaction
from django.utils import timezone

from .intervals import merge_intervals
from .models import AvailabilitySlot, RecurringAvailability
from .timegrid import SLOT_MINUTES, align_inward

# Reference date so that times of day can be merged with the interval helper.
_REF = date(2000, 1, 1)


class InvalidSlot(Exception):
    """The interval is not valid (wrong order, in the past or too short)."""


class InvalidRule(Exception):
    """The recurring rule is not valid."""


def _time_aligned(value: time) -> bool:
    return value.minute % SLOT_MINUTES == 0 and value.second == 0


@transaction.atomic
def add_slot(user, start_at: datetime, end_at: datetime, now: datetime | None = None):
    """Add a free interval and merge it with overlapping ones (FR-10 to FR-12).

    The interval is shrunk to the half-hour grid (start rounded up, end rounded
    down), so it never covers time the user did not mark.
    """
    now = now or timezone.now()
    if end_at <= start_at:
        raise InvalidSlot("Beigu laikam jābūt vēlākam par sākuma laiku.")
    if end_at <= now:
        raise InvalidSlot("Intervāls nedrīkst būt pagātnē.")
    aligned = align_inward(start_at, end_at)
    if aligned is None:
        raise InvalidSlot("Intervālam jābūt vismaz 30 minūtes garam.")
    start_at, end_at = aligned

    # Existing intervals of this user that overlap or touch the new one
    touching = list(
        AvailabilitySlot.objects.filter(
            user=user, start_at__lte=end_at, end_at__gte=start_at
        )
    )
    intervals = [(s.start_at, s.end_at) for s in touching] + [(start_at, end_at)]
    ((merged_start, merged_end),) = merge_intervals(intervals)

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
    """Add a weekly rule and merge it with overlapping rules of the same day."""
    if weekday not in range(7):
        raise InvalidRule("Nepareiza nedēļas diena.")
    if end_time <= start_time:
        raise InvalidRule("Beigu laikam jābūt vēlākam par sākuma laiku.")
    if not (_time_aligned(start_time) and _time_aligned(end_time)):
        raise InvalidRule("Laikiem jābūt ar pusstundas precizitāti.")

    touching = list(
        RecurringAvailability.objects.filter(
            user=user, weekday=weekday, start_time__lte=end_time, end_time__gte=start_time
        )
    )
    intervals = [
        (datetime.combine(_REF, r.start_time), datetime.combine(_REF, r.end_time))
        for r in touching
    ] + [(datetime.combine(_REF, start_time), datetime.combine(_REF, end_time))]
    ((merged_start, merged_end),) = merge_intervals(intervals)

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