"""Views for creating, editing, answering and deleting activities."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from scheduler.services import recalculate_group

from .forms import ActivityForm
from .models import Activity
from .services import (
    InvalidActivity,
    NotAllowed,
    NotAMember,
    create_activity,
    delete_activity,
    respond,
    update_activity,
)


@login_required
def activity_create(request, group_pk):
    """Propose a new activity in a group."""
    group = get_object_or_404(request.user.member_groups, pk=group_pk)
    form = ActivityForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_activity(group, request.user, **form.cleaned_data)
        except InvalidActivity as error:
            form.add_error(None, str(error))
        else:
            recalculate_group(group)
            return redirect("groups:detail", pk=group.pk)
    return render(request, "activities/create.html", {"form": form, "group": group})


@login_required
def activity_edit(request, pk):
    """Edit an activity and its parameters (organizer or group admin)."""
    activity = get_object_or_404(
        Activity, pk=pk, group__in=request.user.member_groups.all()
    )
    initial = {
        "title": activity.title,
        "description": activity.description,
        "duration_min": activity.duration_min,
        "min_participants": activity.min_participants,
        "deadline": timezone.localtime(activity.deadline) if activity.deadline else None,
        "window_start": activity.window_start,
        "window_end": activity.window_end,
        "max_wait_days": activity.max_wait_days,
    }
    form = ActivityForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            update_activity(activity, request.user, **form.cleaned_data)
        except NotAllowed:
            raise PermissionDenied
        except InvalidActivity as error:
            form.add_error(None, str(error))
        else:
            recalculate_group(activity.group)
            messages.success(request, "Aktivitāte saglabāta.")
            return redirect("groups:detail", pk=activity.group_id)
    return render(
        request, "activities/edit.html", {"form": form, "activity": activity}
    )


@login_required
@require_POST
def activity_respond(request, pk):
    """Record whether the user is interested in an activity."""
    activity = get_object_or_404(Activity, pk=pk)
    try:
        respond(activity, request.user, request.POST.get("interested") == "1")
    except NotAMember:
        raise Http404
    except NotAllowed as error:
        messages.error(request, str(error))
        return redirect("groups:detail", pk=activity.group_id)
    recalculate_group(activity.group)
    return redirect("groups:detail", pk=activity.group_id)


@login_required
@require_POST
def activity_delete(request, pk):
    activity = get_object_or_404(Activity, pk=pk)
    group = activity.group
    try:
        delete_activity(activity, request.user)
    except NotAllowed:
        raise PermissionDenied
    recalculate_group(group)
    return redirect("groups:detail", pk=group.pk)