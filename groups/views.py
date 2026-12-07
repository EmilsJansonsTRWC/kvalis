from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from activities.services import activity_overview
from scheduler.services import recalculate_group

from .forms import GroupForm, JoinForm
from .models import Membership
from .services import (
    AlreadyMember,
    CannotRemoveSelf,
    InvalidInviteCode,
    NotAdmin,
    NotInGroup,
    create_group,
    join_group,
    leave_group,
    remove_member,
)


@login_required
def group_list(request):
    """Lietotāja grupu saraksts (FR-09)."""
    groups = request.user.member_groups.order_by("name")
    return render(request, "groups/list.html", {"groups": groups})


@login_required
def group_create(request):
    """Jaunas grupas izveide (FR-04)."""
    form = GroupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        group = create_group(form.cleaned_data["name"], request.user)
        return redirect("groups:detail", pk=group.pk)
    return render(request, "groups/create.html", {"form": form})


@login_required
def group_join(request):
    """Pievienošanās grupai ar uzaicinājuma kodu (FR-06)."""
    form = JoinForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            membership = join_group(request.user, form.cleaned_data["code"])
        except InvalidInviteCode:
            form.add_error("code", "Šāds kods neeksistē.")
        except AlreadyMember:
            form.add_error("code", "Tu jau esi šajā grupā.")
        else:
            return redirect("groups:detail", pk=membership.group.pk)
    return render(request, "groups/join.html", {"form": form})


@login_required
def group_detail(request, pk):
    """Grupas lapa. Redzama tikai tās dalībniekiem (NFR-02)."""
    group = get_object_or_404(request.user.member_groups, pk=pk)
    memberships = group.memberships.select_related("user").order_by("joined_at")
    is_admin = group.memberships.filter(
        user=request.user, role=Membership.Role.ADMIN
    ).exists()
    return render(
        request,
        "groups/detail.html",
        {
            "group": group,
            "memberships": memberships,
            "is_admin": is_admin,
            "activities": activity_overview(group, request.user),
        },
    )


@login_required
@require_POST
def group_leave(request, pk):
    """Lietotājs atstāj grupu (FR-07)."""
    group = get_object_or_404(request.user.member_groups, pk=pk)
    group_deleted = leave_group(request.user, group)
    if not group_deleted:
        recalculate_group(group)
    return redirect("groups:list")


@login_required
@require_POST
def member_remove(request, pk, user_id):
    """Administrators noņem dalībnieku (FR-08)."""
    group = get_object_or_404(request.user.member_groups, pk=pk)
    target = get_object_or_404(get_user_model(), pk=user_id)
    try:
        remove_member(group, request.user, target)
    except NotAdmin:
        raise PermissionDenied
    except (NotInGroup, CannotRemoveSelf):
        raise Http404
    recalculate_group(group)
    return redirect("groups:detail", pk=group.pk)