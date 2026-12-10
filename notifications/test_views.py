from django.urls import reverse

from notifications.models import Notification
from notifications.services import notify


def test_list_requires_login(client):
    response = client.get(reverse("notifications:list"))
    assert response.status_code == 302


def test_list_shows_only_own_notifications(client, alice, bob):
    notify([alice.pk], "Mana ziņa")
    notify([bob.pk], "Cita ziņa")
    client.force_login(alice)
    html = client.get(reverse("notifications:list")).content.decode()
    assert "Mana ziņa" in html
    assert "Cita ziņa" not in html


def test_mark_read_view(client, alice):
    notify([alice.pk], "a")
    notification = Notification.objects.get()
    client.force_login(alice)
    response = client.post(reverse("notifications:read", kwargs={"pk": notification.pk}))
    assert response.status_code == 302
    notification.refresh_from_db()
    assert notification.is_read


def test_cannot_mark_other_users_notification_via_view(client, alice, bob):
    notify([alice.pk], "a")
    notification = Notification.objects.get()
    client.force_login(bob)
    client.post(reverse("notifications:read", kwargs={"pk": notification.pk}))
    notification.refresh_from_db()
    assert not notification.is_read


def test_mark_all_read_view(client, alice):
    notify([alice.pk], "a")
    notify([alice.pk], "b")
    client.force_login(alice)
    client.post(reverse("notifications:read_all"))
    assert not Notification.objects.filter(user=alice, is_read=False).exists()


def test_unread_count_is_available_in_templates(client, alice):
    notify([alice.pk], "a")
    notify([alice.pk], "b")
    client.force_login(alice)
    response = client.get(reverse("notifications:list"))
    assert response.context["unread_count"] == 2