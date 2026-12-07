import pytest
from django.urls import reverse

from groups.models import Membership
from groups.services import create_group, join_group


@pytest.fixture
def group(alice, bob):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    return g


def test_leave_view_removes_membership(client, group, bob):
    client.force_login(bob)
    response = client.post(reverse("groups:leave", kwargs={"pk": group.pk}))
    assert response.status_code == 302
    assert not Membership.objects.filter(group=group, user=bob).exists()


def test_leave_view_rejects_get(client, group, bob):
    client.force_login(bob)
    response = client.get(reverse("groups:leave", kwargs={"pk": group.pk}))
    assert response.status_code == 405


def test_admin_removes_member_via_view(client, group, alice, bob):
    client.force_login(alice)
    url = reverse("groups:remove_member", kwargs={"pk": group.pk, "user_id": bob.pk})
    response = client.post(url)
    assert response.status_code == 302
    assert not Membership.objects.filter(group=group, user=bob).exists()


def test_regular_member_cannot_remove_via_view(client, group, alice, bob):
    client.force_login(bob)
    url = reverse("groups:remove_member", kwargs={"pk": group.pk, "user_id": alice.pk})
    response = client.post(url)
    assert response.status_code == 403
    assert Membership.objects.filter(group=group, user=alice).exists()