"""Views for scheduled events, confirmations and diagnostics."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .services import alternative_slots

from activities.models import Activity

from .models import ScheduledEvent
from .services import (
    NotParticipant,
    NotPending,
    OrganizerCannotDecline,
    confirm_event,
    decline_event,
    explain_activity,
    schedule_overview,
)


@login_required
def group_schedule(request, group_pk):
    """List of the group's scheduled times; visible to members only."""
    group = get_object_or_404(request.user.member_groups, pk=group_pk)
    items = schedule_overview(group, request.user)
    return render(request, "scheduler/schedule.html", {"group": group, "items": items})


@login_required
@require_POST
def event_confirm(request, pk):
    event = get_object_or_404(ScheduledEvent, pk=pk)
    group_pk = event.activity.group_id
    try:
        confirm_event(event, request.user)
    except (NotParticipant, NotPending):
        raise Http404
    return redirect("scheduler:schedule", group_pk=group_pk)


@login_required
@require_POST
def event_decline(request, pk):
    event = get_object_or_404(ScheduledEvent, pk=pk)
    group_pk = event.activity.group_id
    try:
        decline_event(event, request.user)
    except (NotParticipant, NotPending):
        raise Http404
    except OrganizerCannotDecline as error:
        messages.error(request, str(error))
    return redirect("scheduler:schedule", group_pk=group_pk)


@login_required
def activity_diagnosis(request, pk):
    """Show why an activity cannot be scheduled; visible to group members only."""
    activity = get_object_or_404(
        Activity, pk=pk, group__in=request.user.member_groups.all()
    )
    diagnosis = explain_activity(activity)
    if diagnosis is None:
        raise Http404

    involved = diagnosis.absent | diagnosis.attendees | diagnosis.no_availability
    users = get_user_model().objects.in_bulk(involved)
    context = {
        "activity": activity,
        "diagnosis": diagnosis,
        "attendees": [users[u] for u in sorted(diagnosis.attendees)],
        "absent": [users[u] for u in sorted(diagnosis.absent)],
        "no_time_users": [users[u] for u in sorted(diagnosis.no_availability)],
    }
    return render(request, "scheduler/diagnosis.html", context)

@login_required
def activity_options(request, pk):
    """Show other good times for an activity; visible to group members only."""
    activity = get_object_or_404(
        Activity, pk=pk, group__in=request.user.member_groups.all()
    )
    context = {"activity": activity, "options": alternative_slots(activity)}
    return render(request, "scheduler/options.html", context)