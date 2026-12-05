from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import ActivityForm
from .models import Activity
from .services import (
    InvalidActivity,
    NotAllowed,
    NotAMember,
    create_activity,
    delete_activity,
    respond,
)


@login_required
def activity_create(request, group_pk):
    """Jaunas aktivitātes ierosināšana grupā."""
    group = get_object_or_404(request.user.member_groups, pk=group_pk)
    form = ActivityForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_activity(group, request.user, **form.cleaned_data)
        except InvalidActivity as error:
            form.add_error(None, str(error))
        else:
            return redirect("groups:detail", pk=group.pk)
    return render(request, "activities/create.html", {"form": form, "group": group})


@login_required
@require_POST
def activity_respond(request, pk):
    """Atzīmē, vai aktivitāte interesē lietotāju."""
    activity = get_object_or_404(Activity, pk=pk)
    try:
        respond(activity, request.user, request.POST.get("interested") == "1")
    except NotAMember:
        raise Http404
    return redirect("groups:detail", pk=activity.group_id)


@login_required
@require_POST
def activity_delete(request, pk):
    activity = get_object_or_404(Activity, pk=pk)
    group_pk = activity.group_id
    try:
        delete_activity(activity, request.user)
    except NotAllowed:
        raise PermissionDenied
    return redirect("groups:detail", pk=group_pk)