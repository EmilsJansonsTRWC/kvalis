"""The user's personal calendar: all plans from all groups plus free time."""
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from availability.grid import DAYS, parse_week, week_window
from availability.week import free_intervals

from .calendar_grid import PlannedEvent, build_calendar_week
from .conflicts import find_conflicts
from .models import ScheduledParticipant


@login_required
def my_calendar(request):
    """Show one week with the user's free time, planned activities and conflicts."""
    tz = timezone.get_current_timezone()
    today = timezone.localdate()
    monday = parse_week(request.GET.get("week"), today)
    window = week_window(monday, tz)

    participations = (
        ScheduledParticipant.objects.filter(
            user=request.user,
            event__end_at__gt=window[0],
            event__start_at__lt=window[1],
        )
        .select_related("event__activity__group")
        .order_by("event__start_at")
    )
    events = [
        PlannedEvent(
            event_id=p.event_id,
            title=p.event.activity.title,
            group=p.event.activity.group.name,
            status=p.event.activity.status,
            start=p.event.start_at,
            end=p.event.end_at,
        )
        for p in participations
    ]
    context = {
        "rows": build_calendar_week(free_intervals(request.user, window), events, monday, tz),
        "days": [monday + timedelta(days=i) for i in range(DAYS)],
        "events": events,
        "conflicts": find_conflicts(events),
        "prev_week": (monday - timedelta(days=7)).isoformat(),
        "next_week": (monday + timedelta(days=7)).isoformat(),
        "this_week": parse_week(None, today).isoformat(),
    }
    return render(request, "scheduler/calendar.html", context)