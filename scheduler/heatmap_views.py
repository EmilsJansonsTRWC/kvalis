from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from availability.grid import build_heatmap, parse_week, to_rows

from .services import group_free_time


@login_required
def group_heatmap(request, group_pk):
    """Grupas siltumkarte: cik dalībnieku ir brīvi katrā stundā. Redzama tikai dalībniekiem."""
    group = get_object_or_404(request.user.member_groups, pk=group_pk)
    tz = timezone.get_current_timezone()
    today = timezone.localdate()
    monday = parse_week(request.GET.get("week"), today)

    availability = group_free_time(group)
    members = len(availability)
    grid = build_heatmap(availability, monday, tz)
    context = {
        "group": group,
        "members": members,
        "best": max((value for row in grid for value in row), default=0),
        "rows": to_rows(grid, scale=members),
        "days": [monday + timedelta(days=i) for i in range(7)],
        "prev_week": (monday - timedelta(days=7)).isoformat(),
        "next_week": (monday + timedelta(days=7)).isoformat(),
        "this_week": parse_week(None, today).isoformat(),
    }
    return render(request, "scheduler/heatmap.html", context)