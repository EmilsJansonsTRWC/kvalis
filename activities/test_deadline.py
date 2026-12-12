from datetime import datetime, timezone

import pytest
from django.urls import reverse

from activities.models import Activity
from activities.services import InvalidActivity, create_activity
from groups.services import create_group

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def group(alice):
    return create_group("Draugi", alice)


def test_deadline_is_saved(group, alice):
    deadline = datetime(2030, 1, 20, 18, 0, tzinfo=timezone.utc)
    activity = create_activity(
        group, alice, "Boulings", "", 120, 2, deadline=deadline, now=NOW
    )
    assert activity.deadline == deadline


def test_deadline_is_optional(group, alice):
    activity = create_activity(group, alice, "Boulings", "", 120, 2, now=NOW)
    assert activity.deadline is None


def test_past_deadline_raises(group, alice):
    with pytest.raises(InvalidActivity):
        create_activity(
            group, alice, "Boulings", "", 120, 2,
            deadline=datetime(2029, 12, 31, tzinfo=timezone.utc), now=NOW,
        )


def test_deadline_equal_to_now_raises(group, alice):
    with pytest.raises(InvalidActivity):
        create_activity(group, alice, "Boulings", "", 120, 2, deadline=NOW, now=NOW)


def test_form_accepts_deadline(client, group, alice):
    client.force_login(alice)
    response = client.post(
        reverse("activities:create", kwargs={"group_pk": group.pk}),
        {
            "title": "Boulings",
            "description": "",
            "duration_min": 120,
            "min_participants": 2,
            "deadline": "2035-01-10T18:00",
        },
    )
    assert response.status_code == 302
    assert Activity.objects.get().deadline is not None


def test_form_rejects_past_deadline(client, group, alice):
    client.force_login(alice)
    response = client.post(
        reverse("activities:create", kwargs={"group_pk": group.pk}),
        {
            "title": "Boulings",
            "description": "",
            "duration_min": 120,
            "min_participants": 2,
            "deadline": "2020-01-10T18:00",
        },
    )
    assert response.status_code == 200
    assert Activity.objects.count() == 0