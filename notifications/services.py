from django.utils import timezone

from .models import Notification

MAX_MESSAGE_LENGTH = 255


def describe_time(start, end) -> str:
    """Laika intervāls lasāmā veidā vietējā laikā, piem. "10.01.2030 11:00-13:00"."""
    start = timezone.localtime(start)
    end = timezone.localtime(end)
    return f"{start:%d.%m.%Y %H:%M}-{end:%H:%M}"


def notify(user_ids, message: str, group=None) -> None:
    """Nosūta vienu paziņojumu katram norādītajam lietotājam (dublikāti tiek ignorēti)."""
    Notification.objects.bulk_create(
        [
            Notification(user_id=user_id, group=group, message=message[:MAX_MESSAGE_LENGTH])
            for user_id in set(user_ids)
        ]
    )


def unread_count(user) -> int:
    return Notification.objects.filter(user=user, is_read=False).count()


def mark_read(user, notification_id: int) -> bool:
    """Atzīmē lietotāja paziņojumu kā izlasītu. Cita lietotāja paziņojumu mainīt nevar."""
    updated = Notification.objects.filter(pk=notification_id, user=user).update(
        is_read=True
    )
    return updated > 0


def mark_all_read(user) -> int:
    """Atzīmē visus lietotāja paziņojumus kā izlasītus; atgriež izmainīto skaitu."""
    return Notification.objects.filter(user=user, is_read=False).update(is_read=True)