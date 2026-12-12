from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from .grid import build_week_grid, parse_week, to_rows, week_window
from .week import free_intervals


@login_required
def week_view(request):
    """Lietotāja pieejamība nedēļas režģī (FR-14)."""
    tz = timezone.get_current_timezone()
    today = timezone.localdate()
    monday = parse_week(request.GET.get("week"), today)
    intervals = free_intervals(request.user, week_window(monday, tz))
    grid = build_week_grid(intervals, monday, tz)
    context = {
        "rows": to_rows(grid, scale=1),
        "days": [monday + timedelta(days=i) for i in range(7)],
        "prev_week": (monday - timedelta(days=7)).isoformat(),
        "next_week": (monday + timedelta(days=7)).isoformat(),
        "this_week": parse_week(None, today).isoformat(),
    }
    return render(request, "availability/week.html", context)