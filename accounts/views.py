from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import RegisterForm


def register(request):
    """Izveido jaunu lietotāju un uzreiz piesakās sistēmā."""
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("groups:list")
    return render(request, "registration/register.html", {"form": form})