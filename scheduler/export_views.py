from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .export import events_for_user
from .ical import build_calendar


@login_required
def calendar_export(request, group_pk=None):
    """Lejupielādē lietotāja saplānotos laikus .ics failā (visus vai vienas grupas)."""
    group = None
    if group_pk is not None:
        group = get_object_or_404(request.user.member_groups, pk=group_pk)
    events = events_for_user(request.user, group)
    name = f"TimeSync: {group.name}" if group else "TimeSync"
    response = HttpResponse(
        build_calendar(events, timezone.now(), name),
        content_type="text/calendar; charset=utf-8",
    )
    response["Content-Disposition"] = 'attachment; filename="timesync.ics"'
    return response