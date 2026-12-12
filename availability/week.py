from django.utils import timezone

from .intervals import Interval, merge_intervals
from .models import AvailabilitySlot, RecurringAvailability
from .recurrence import expand_weekly


def free_intervals(user, window: Interval) -> list[Interval]:
    """Lietotāja brīvais laiks norādītajā logā: vienreizējie intervāli un izvērstie noteikumi."""
    start, end = window
    intervals = [
        (slot.start_at, slot.end_at)
        for slot in AvailabilitySlot.objects.filter(
            user=user, end_at__gt=start, start_at__lt=end
        )
    ]
    rules = [
        (rule.weekday, rule.start_time, rule.end_time)
        for rule in RecurringAvailability.objects.filter(user=user)
    ]
    intervals.extend(expand_weekly(rules, window, timezone.get_current_timezone()))
    return merge_intervals(intervals)