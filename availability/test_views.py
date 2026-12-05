import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from availability.models import AvailabilitySlot

User = get_user_model()


@pytest.fixture
def alice(db):
    return User.objects.create_user("alice", password="test12345")


def test_availability_requires_login(client):
    response = client.get(reverse("availability:list"))
    assert response.status_code == 302


def test_add_slot_via_form(client, alice):
    client.force_login(alice)
    response = client.post(
        reverse("availability:list"),
        {"start_at": "2035-01-10T09:00", "end_at": "2035-01-10T12:00"},
    )
    assert response.status_code == 302
    assert AvailabilitySlot.objects.filter(user=alice).count() == 1


def test_invalid_slot_shows_error(client, alice):
    client.force_login(alice)
    response = client.post(
        reverse("availability:list"),
        {"start_at": "2035-01-10T12:00", "end_at": "2035-01-10T09:00"},
    )
    assert response.status_code == 200
    assert "vēlākam" in response.content.decode()