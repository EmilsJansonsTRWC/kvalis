from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from activities.services import activity_overview

from .forms import GroupForm, JoinForm
from .services import AlreadyMember, InvalidInviteCode, create_group, join_group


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
    return render(
        request,
        "groups/detail.html",
        {
            "group": group,
            "memberships": memberships,
            "activities": activity_overview(group, request.user),
        },
    )