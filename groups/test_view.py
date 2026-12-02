import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from groups.models import Group
from groups.services import create_group

User = get_user_model()


@pytest.fixture
def alice(db):
    return User.objects.create_user("alice", password="test12345")


@pytest.fixture
def bob(db):
    return User.objects.create_user("bob", password="test12345")


def test_group_list_requires_login(client):
    response = client.get(reverse("groups:list"))
    assert response.status_code == 302
    assert "/accounts/login/" in response.url


def test_create_group_view(client, alice):
    client.force_login(alice)
    response = client.post(reverse("groups:create"), {"name": "Draugi"})
    group = Group.objects.get(name="Draugi")
    assert response.status_code == 302
    assert response.url == reverse("groups:detail", kwargs={"pk": group.pk})


def test_join_group_view(client, alice, bob):
    group = create_group("Draugi", alice)
    client.force_login(bob)
    response = client.post(reverse("groups:join"), {"code": group.invite_code})
    assert response.status_code == 302
    assert group.memberships.filter(user=bob).exists()


def test_join_with_invalid_code_shows_error(client, bob):
    client.force_login(bob)
    response = client.post(reverse("groups:join"), {"code": "NEEKSISTE"})
    assert response.status_code == 200
    assert "neeksistē" in response.content.decode()


def test_group_detail_denied_for_non_member(client, alice, bob):
    group = create_group("Draugi", alice)
    client.force_login(bob)
    response = client.get(reverse("groups:detail", kwargs={"pk": group.pk}))
    assert response.status_code == 404


def test_register_creates_user_and_logs_in(client, db):
    response = client.post(
        reverse("register"),
        {
            "username": "jauns",
            "email": "jauns@example.com",
            "password1": "Drosa-Parole-123",
            "password2": "Drosa-Parole-123",
        },
    )
    assert response.status_code == 302
    assert User.objects.filter(username="jauns").exists()