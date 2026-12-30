"""A user's free time inside a time window.

Combines the two sources of availability (one-off slots and weekly rules)
into plain interval lists that the scheduler and the views can work with.
"""
from django.utils import timezone

from .intervals import Interval, merge_intervals
from .models import AvailabilitySlot, RecurringAvailability
from .recurrence import expand_weekly


def one_off_intervals(user, window: Interval) -> list[Interval]:
    """The user's one-off free intervals that overlap the window."""
    # Take every slot that overlaps the window at least partly.
    start, end = window
    return merge_intervals(
        [
            (slot.start_at, slot.end_at)
            for slot in AvailabilitySlot.objects.filter(
                user=user, end_at__gt=start, start_at__lt=end
            )
        ]
    )


def rule_intervals(user, window: Interval) -> list[Interval]:
    """The user's weekly rules expanded into intervals inside the window.

    Rules hold local times, so they are expanded in the current time zone;
    this keeps "18:00" correct when daylight saving time changes.
    """
    # Convert the stored rules to plain tuples and expand them for this window.
    rules = [
        (rule.weekday, rule.start_time, rule.end_time)
        for rule in RecurringAvailability.objects.filter(user=user)
    ]
    return expand_weekly(rules, window, timezone.get_current_timezone())


def free_intervals(user, window: Interval) -> list[Interval]:
    """All free time of the user in the window: one-off intervals plus rules."""
    # Combine both sources and merge them into continuous blocks.
    return merge_intervals(one_off_intervals(user, window) + rule_intervals(user, window))
