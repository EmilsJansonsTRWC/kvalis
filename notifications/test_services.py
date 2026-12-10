from datetime import datetime, timezone

from notifications.models import Notification
from notifications.services import (
    describe_time,
    mark_all_read,
    mark_read,
    notify,
    unread_count,
)


def test_notify_creates_one_per_user(alice, bob):
    notify([alice.pk, bob.pk, alice.pk], "Sveiki")
    assert Notification.objects.filter(user=alice).count() == 1
    assert Notification.objects.count() == 2


def test_long_message_is_truncated(alice):
    notify([alice.pk], "x" * 400)
    assert len(Notification.objects.get().message) == 255


def test_unread_count(alice):
    notify([alice.pk], "a")
    notify([alice.pk], "b")
    assert unread_count(alice) == 2


def test_mark_read_own_notification(alice):
    notify([alice.pk], "a")
    notification = Notification.objects.get()
    assert mark_read(alice, notification.pk) is True
    assert unread_count(alice) == 0


def test_cannot_mark_other_users_notification(alice, bob):
    notify([alice.pk], "a")
    notification = Notification.objects.get()
    assert mark_read(bob, notification.pk) is False
    assert unread_count(alice) == 1


def test_mark_all_read_only_affects_own(alice, bob):
    notify([alice.pk, bob.pk], "a")
    notify([alice.pk], "b")
    assert mark_all_read(alice) == 2
    assert unread_count(alice) == 0
    assert unread_count(bob) == 1


def test_describe_time_uses_local_time():
    start = datetime(2030, 1, 10, 9, 0, tzinfo=timezone.utc)
    end = datetime(2030, 1, 10, 11, 0, tzinfo=timezone.utc)
    assert describe_time(start, end) == "10.01.2030 11:00-13:00"