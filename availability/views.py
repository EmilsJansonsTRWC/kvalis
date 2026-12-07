from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from scheduler.services import recalculate_for_user

from .forms import RuleForm, SlotForm
from .services import (
    InvalidRule,
    InvalidSlot,
    add_rule,
    add_slot,
    delete_rule,
    delete_slot,
)


@login_required
def slot_list(request):
    """Lietotāja nākotnes intervālu saraksts un jauna intervāla pievienošana."""
    form = SlotForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            add_slot(
                request.user, form.cleaned_data["start_at"], form.cleaned_data["end_at"]
            )
        except InvalidSlot as error:
            form.add_error(None, str(error))
        else:
            recalculate_for_user(request.user)
            return redirect("availability:list")
    slots = request.user.availability_slots.filter(end_at__gt=timezone.now())
    return render(request, "availability/list.html", {"form": form, "slots": slots})


@login_required
@require_POST
def slot_delete(request, pk):
    delete_slot(request.user, pk)
    recalculate_for_user(request.user)
    return redirect("availability:list")


@login_required
def weekly_list(request):
    """Atkārtotie nedēļas noteikumi un jauna noteikuma pievienošana."""
    form = RuleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            add_rule(request.user, **form.cleaned_data)
        except InvalidRule as error:
            form.add_error(None, str(error))
        else:
            recalculate_for_user(request.user)
            return redirect("availability:weekly")
    rules = request.user.recurring_rules.all()
    return render(request, "availability/weekly.html", {"form": form, "rules": rules})


@login_required
@require_POST
def weekly_delete(request, pk):
    delete_rule(request.user, pk)
    recalculate_for_user(request.user)
    return redirect("availability:weekly")