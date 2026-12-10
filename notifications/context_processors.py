from .services import unread_count


def unread_notifications(request):
    """Nelasīto paziņojumu skaits, kas pieejams visās veidnēs."""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return {"unread_count": unread_count(user)}
    return {}