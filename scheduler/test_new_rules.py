from datetime import datetime, time, timezone

import pytest

from activities.models import Activity
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from django.urls import reverse
from groups.services import create_group, join_group
from notifications.models import Notification
from scheduler.models import ScheduledEvent
from scheduler.services import (
    OrganizerCannotDecline,
    confirm_event,
    decline_event,
    recalculate_group,
)

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10, minute=0):
    return datetime(2030, 1, day, hour, minute, tzinfo=timezone.utc)


def free(user, start, end, day=10):
    AvailabilitySlot.objects.create(user=user, start_at=dt(start, day), end_at=dt(end, day))


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


def test_without_a_minimum_everybody_interested_must_fit(group, alice, bob, carol):
    free(alice, 9, 13)
    free(bob, 9, 13)
    free(carol, 15, 16)
    activity = create_activity(group, alice, "Boulings", "", 60, now=NOW)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.UNSCHEDULABLE


def test_without_a_minimum_activity_is_scheduled_when_all_fit(group, alice, bob):
    free(alice, 9, 13)
    free(bob, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, now=NOW)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    assert (event.start_at, event.end_at) == (dt(9), dt(10))


def test_organizer_is_always_part_of_the_event(group, alice, bob, carol):
    # bob and carol are both free at 09:00, but only alice and bob at 12:00
    free(alice, 12, 13)
    free(bob, 9, 10)
    free(bob, 12, 13)
    free(carol, 9, 10)
    activity = create_activity(group, alice, "Boulings", "", 60, 2, now=NOW)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    users = set(event.participants.values_list("user_id", flat=True))
    assert event.start_at == dt(12)
    assert users == {alice.pk, bob.pk}
    assert Notification.objects.filter(user=carol, message__contains="neder").exists()


def test_daily_window_is_respected(group, alice, bob):
    # Free 09:00-20:00 UTC; the activity may only take place 14:00-17:00 Riga (12:00-15:00 UTC)
    free(alice, 9, 20)
    free(bob, 9, 20)
    activity = create_activity(
        group, alice, "Kafija", "", 120, 2, window_start=time(14), window_end=time(17), now=NOW
    )
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    assert event.start_at == dt(12)
    assert event.end_at == dt(14)


def test_planning_horizon_starts_on_a_half_hour(group, alice, bob):
    now = datetime(2030, 1, 1, 9, 10, tzinfo=timezone.utc)
    for user in (alice, bob):
        AvailabilitySlot.objects.create(user=user, start_at=dt(8, 1), end_at=dt(12, 1))
    activity = create_activity(group, alice, "Boulings", "", 60, 2, now=now)
    respond(activity, bob, True)
    recalculate_group(group, now=now)
    event = ScheduledEvent.objects.get(activity=activity)
    assert event.start_at == dt(9, 1, minute=30)


def test_organizer_cannot_decline_the_event(group, alice, bob):
    free(alice, 9, 13)
    free(bob, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, 2, now=NOW)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    with pytest.raises(OrganizerCannotDecline):
        decline_event(event, alice, now=NOW)


def test_decline_view_shows_error_for_the_organizer(client, group, alice, bob):
    free(alice, 9, 13)
    free(bob, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, 2, now=NOW)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    client.force_login(alice)
    response = client.post(reverse("scheduler:decline", kwargs={"pk": event.pk}))
    assert response.status_code == 302
    activity.refresh_from_db()
    assert activity.status == Activity.Status.SCHEDULED


def test_event_without_organizer_does_not_exist_after_everybody_confirms(group, alice, bob):
    free(alice, 9, 13)
    free(bob, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, 2, now=NOW)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice)
    confirm_event(event, bob)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.CONFIRMED