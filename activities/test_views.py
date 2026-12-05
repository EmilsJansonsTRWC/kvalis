import pytest
from django.urls import reverse

from activities.models import Activity, ActivityResponse
from groups.services import create_group, join_group


@pytest.fixture
def group(alice, bob):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    return g


VALID = {
    "title": "Boulings",
    "description": "",
    "duration_min": 120,
    "min_participants": 2,
}


def test_create_activity_view(client, group, alice):
    client.force_login(alice)
    response = client.post(
        reverse("activities:create", kwargs={"group_pk": group.pk}), VALID
    )
    assert response.status_code == 302
    assert Activity.objects.filter(group=group, title="Boulings").exists()


def test_invalid_duration_shows_form_again(client, group, alice):
    client.force_login(alice)
    response = client.post(
        reverse("activities:create", kwargs={"group_pk": group.pk}),
        {**VALID, "duration_min": 5},
    )
    assert response.status_code == 200
    assert Activity.objects.count() == 0


def test_non_member_cannot_open_create_page(client, group, carol):
    client.force_login(carol)
    response = client.get(reverse("activities:create", kwargs={"group_pk": group.pk}))
    assert response.status_code == 404


def test_respond_view_saves_answer(client, group, alice, bob):
    client.force_login(alice)
    client.post(reverse("activities:create", kwargs={"group_pk": group.pk}), VALID)
    activity = Activity.objects.get()
    client.force_login(bob)
    response = client.post(
        reverse("activities:respond", kwargs={"pk": activity.pk}), {"interested": "0"}
    )
    assert response.status_code == 302
    assert ActivityResponse.objects.get(activity=activity, user=bob).interested is False


def test_group_page_lists_activities(client, group, alice):
    client.force_login(alice)
    client.post(reverse("activities:create", kwargs={"group_pk": group.pk}), VALID)
    response = client.get(reverse("groups:detail", kwargs={"pk": group.pk}))
    assert "Boulings" in response.content.decode()