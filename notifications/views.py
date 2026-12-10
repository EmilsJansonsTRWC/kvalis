from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .services import mark_all_read, mark_read


@login_required
def notification_list(request):
    notifications = request.user.notifications.select_related("group")[:100]
    return render(
        request, "notifications/list.html", {"notifications": notifications}
    )


@login_required
@require_POST
def notification_read(request, pk):
    mark_read(request.user, pk)
    return redirect("notifications:list")


@login_required
@require_POST
def notification_read_all(request):
    mark_all_read(request.user)
    return redirect("notifications:list")