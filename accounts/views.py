from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import ProfileForm, RegisterForm


def register(request):
    """Izveido jaunu lietotāju un uzreiz piesakās sistēmā."""
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("groups:list")
    return render(request, "registration/register.html", {"form": form})


@login_required
def profile(request):
    """Lietotāja vārda un e-pasta maiņa (FR-03)."""
    form = ProfileForm(request.POST or None, instance=request.user)
    saved = False
    if request.method == "POST" and form.is_valid():
        form.save()
        saved = True
    return render(request, "accounts/profile.html", {"form": form, "saved": saved})