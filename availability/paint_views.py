"""Views for painting free time on the half-hour week grid."""
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from scheduler.services import recalculate_for_user

from .grid import (
    DAYS,
    build_paint_rows,
    intervals_to_cells,
    parse_cells,
    parse_week,
    past_cells,
    rules_to_cells,
    week_window,
)
from .models import RecurringAvailability
from .services import MAX_REPEAT_WEEKS, set_week_availability, set_weekly_rules
from .week import one_off_intervals, rule_intervals

# Short day names for the column headings of a specific week.
WEEKDAY_NAMES = ["Pr", "Ot", "Tr", "Ce", "Pk", "Se", "Sv"]


def _parse_repeat(value) -> int:
    """Number of following weeks to copy to, limited to 0..MAX_REPEAT_WEEKS."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(number, MAX_REPEAT_WEEKS))


@login_required
def week_paint(request):
    """Paint free time for one specific week.

    GET shows the grid (painted, locked and past cells); POST saves the
    painted cells, optionally copies them to the following weeks, recalculates
    the user's plans in all groups and redirects back to the same week.
    """
    # Work out which week is shown: the form or the link may give a date.
    tz = timezone.get_current_timezone()
    today = timezone.localdate()
    monday = parse_week(request.POST.get("week") or request.GET.get("week"), today)

    # Save the painted cells, then recalculate the user's plans in all groups,
    # because changed availability can move activities.
    if request.method == "POST":
        repeat = _parse_repeat(request.POST.get("repeat"))
        set_week_availability(
            request.user, monday, parse_cells(request.POST.get("cells")), repeat_weeks=repeat
        )
        recalculate_for_user(request.user)
        text = "Pieejamība saglabāta"
        if repeat:
            text += f" un nokopēta uz nākamajām {repeat} nedēļām"
        messages.success(request, text + ".")
        return redirect(f"{reverse('availability:week')}?week={monday.isoformat()}")

    # Build the grid for display: free time from weekly rules is locked, the
    # rest of the painted time is editable, and past cells are blocked.
    window = week_window(monday, tz)
    locked = intervals_to_cells(rule_intervals(request.user, window), monday, tz)
    painted = intervals_to_cells(one_off_intervals(request.user, window), monday, tz) - locked
    past = past_cells(monday, tz, timezone.now())
    # Pass the grid and the links to neighbouring weeks to the template.
    context = {
        "mode": "week",
        "rows": build_paint_rows(painted, locked, past),
        "headers": [
            f"{WEEKDAY_NAMES[i]} {(monday + timedelta(days=i)):%d.%m.}" for i in range(DAYS)
        ],
        "monday": monday.isoformat(),
        "prev_week": (monday - timedelta(days=7)).isoformat(),
        "next_week": (monday + timedelta(days=7)).isoformat(),
        "this_week": parse_week(None, today).isoformat(),
        "repeat_choices": [0, 1, 2, 3, 4, 6, 8, MAX_REPEAT_WEEKS],
    }
    return render(request, "availability/paint.html", context)


@login_required
def typical_paint(request):
    """Paint the typical week that repeats every week.

    GET shows the saved weekly rules as painted cells; POST replaces the rules
    with the painted cells and recalculates the user's plans.
    """
    # Replace the weekly rules with the painted cells and recalculate plans.
    if request.method == "POST":
        set_weekly_rules(request.user, parse_cells(request.POST.get("cells")))
        recalculate_for_user(request.user)
        messages.success(request, "Tipiskā nedēļa saglabāta.")
        return redirect("availability:weekly")

    # Show the saved weekly rules as painted cells.
    rules = [
        (rule.weekday, rule.start_time, rule.end_time)
        for rule in RecurringAvailability.objects.filter(user=request.user)
    ]
    context = {
        "mode": "typical",
        "rows": build_paint_rows(rules_to_cells(rules)),
        "headers": ["Pirmdiena", "Otrdiena", "Trešdiena", "Ceturtdiena", "Piektdiena", "Sestdiena", "Svētdiena"],
    }
    return render(request, "availability/paint.html", context)
