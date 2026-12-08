from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from activities.models import Activity

from .models import ScheduledEvent
from .services import (
    NotParticipant,
    NotPending,
    confirm_event,
    decline_event,
    explain_activity,
    schedule_overview,
)


@login_required
def group_schedule(request, group_pk):
    """Grupas saplānoto laiku saraksts. Redzams tikai dalībniekiem."""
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
    return redirect("scheduler:schedule", group_pk=group_pk)


@login_required
def activity_diagnosis(request, pk):
    """Parāda, kāpēc aktivitāti nevar saplānot. Redzams tikai grupas dalībniekiem."""
    activity = get_object_or_404(
        Activity, pk=pk, group__in=request.user.member_groups.all()
    )
    diagnosis = explain_activity(activity)
    if diagnosis is None:
        raise Http404

    involved = set(diagnosis.no_availability) | set(diagnosis.blockers)
    users = get_user_model().objects.in_bulk(involved)
    context = {
        "activity": activity,
        "diagnosis": diagnosis,
        "no_time_users": [users[u] for u in sorted(diagnosis.no_availability)],
        "blockers": [
            {"user": users[u], "start": slot[0], "end": slot[1]}
            for u, slot in diagnosis.blockers.items()
        ],
        "longest_min": int(diagnosis.longest_common.total_seconds() // 60),
        "shortfall_min": int(diagnosis.shortfall.total_seconds() // 60),
    }
    return render(request, "scheduler/diagnosis.html", context)