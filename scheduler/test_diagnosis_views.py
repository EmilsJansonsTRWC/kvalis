from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.services import recalculate_group


@pytest.fixture
def blocked(alice, bob, carol):
    """Grupa, kurā aktivitāti nevar saplānot: vajag 3, bet carol ir brīva citā laikā."""
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    join_group(carol, group.invite_code)
    start = (timezone.now() + timedelta(days=5)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )
    for user in (alice, bob):
        AvailabilitySlot.objects.create(
            user=user, start_at=start, end_at=start + timedelta(hours=4)
        )
    AvailabilitySlot.objects.create(
        user=carol, start_at=start + timedelta(hours=6), end_at=start + timedelta(hours=7)
    )
    activity = create_activity(group, alice, "Boulings", "", 60, 3)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group)
    return group, activity


def test_diagnosis_page_names_the_absent_user(client, blocked, alice):
    _, activity = blocked
    client.force_login(alice)
    response = client.get(reverse("scheduler:diagnosis", kwargs={"pk": activity.pk}))
    assert response.status_code == 200
    assert "carol" in response.content.decode()


def test_diagnosis_page_denied_for_non_member(client, blocked):
    _, activity = blocked
    outsider = get_user_model().objects.create_user("dave", password="test12345")
    client.force_login(outsider)
    response = client.get(reverse("scheduler:diagnosis", kwargs={"pk": activity.pk}))
    assert response.status_code == 404


def test_diagnosis_page_not_found_for_schedulable_activity(client, blocked, alice):
    _, activity = blocked
    Activity.objects.filter(pk=activity.pk).update(status=Activity.Status.PROPOSED)
    client.force_login(alice)
    response = client.get(reverse("scheduler:diagnosis", kwargs={"pk": activity.pk}))
    assert response.status_code == 404