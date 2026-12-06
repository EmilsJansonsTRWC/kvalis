from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.models import ScheduledEvent
from scheduler.services import recalculate_group


@pytest.fixture
def planned(alice, bob):
    """Grupa ar vienu saplānotu aktivitāti (alice un bob ir brīvi un ieinteresēti)."""
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    start = (timezone.now() + timedelta(days=5)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )
    for user in (alice, bob):
        AvailabilitySlot.objects.create(
            user=user, start_at=start, end_at=start + timedelta(hours=4)
        )
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    respond(activity, bob, True)
    recalculate_group(group)
    return group, activity


def test_schedule_page_requires_membership(client, planned, carol):
    group, _ = planned
    client.force_login(carol)
    response = client.get(reverse("scheduler:schedule", kwargs={"group_pk": group.pk}))
    assert response.status_code == 404


def test_schedule_page_lists_event(client, planned, alice):
    group, _ = planned
    client.force_login(alice)
    response = client.get(reverse("scheduler:schedule", kwargs={"group_pk": group.pk}))
    assert response.status_code == 200
    assert "Boulings" in response.content.decode()


def test_confirm_view(client, planned, bob):
    _, activity = planned
    event = ScheduledEvent.objects.get(activity=activity)
    client.force_login(bob)
    response = client.post(reverse("scheduler:confirm", kwargs={"pk": event.pk}))
    assert response.status_code == 302
    assert event.participants.get(user=bob).confirmed is True


def test_decline_view_triggers_replanning(client, planned, bob):
    _, activity = planned
    event = ScheduledEvent.objects.get(activity=activity)
    client.force_login(bob)
    response = client.post(reverse("scheduler:decline", kwargs={"pk": event.pk}))
    assert response.status_code == 302
    activity.refresh_from_db()
    assert activity.status == Activity.Status.PROPOSED
    assert not ScheduledEvent.objects.filter(activity=activity).exists()