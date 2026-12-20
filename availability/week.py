"""A user's free time inside a time window."""
from .intervals import Interval, merge_intervals
from .models import AvailabilitySlot, RecurringAvailability
from .recurrence import expand_weekly
from django.utils import timezone


def one_off_intervals(user, window: Interval) -> list[Interval]:
    """The user's one-off free intervals that overlap the window."""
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
    """The user's weekly rules expanded into intervals inside the window."""
    rules = [
        (rule.weekday, rule.start_time, rule.end_time)
        for rule in RecurringAvailability.objects.filter(user=user)
    ]
    return expand_weekly(rules, window, timezone.get_current_timezone())


def free_intervals(user, window: Interval) -> list[Interval]:
    """All free time of the user in the window: one-off intervals plus rules."""
    return merge_intervals(one_off_intervals(user, window) + rule_intervals(user, window))