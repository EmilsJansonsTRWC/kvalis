from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import ScheduledEvent
from .services import (
    NotParticipant,
    NotPending,
    confirm_event,
    decline_event,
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