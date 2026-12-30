"""Tests for members who become interested after a time is already planned."""
from datetime import datetime, timedelta, timezone

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone as dj_timezone

from activities.models import Activity
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from notifications.models import Notification
from scheduler.models import ScheduledEvent
from scheduler.services import (
    confirm_event,
    recalculate_group,
    respond_and_replan,
)

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def free(user, start=9, end=13, day=10):
    AvailabilitySlot.objects.create(user=user, start_at=dt(start, day), end_at=dt(end, day))


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


def confirmed_activity(group, alice, bob, title="Boulings"):
    """A two hour activity of alice and bob, confirmed at 9-11."""
    free(alice)
    free(bob)
    activity = create_activity(group, alice, title, "", 120, 2)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice, now=NOW)
    confirm_event(event, bob, now=NOW)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.CONFIRMED
    return activity


def messages_of(user):
    return list(Notification.objects.filter(user=user).values_list("message", flat=True))


def test_late_joiner_who_is_free_joins_confirmed_activity(group, alice, bob, carol):
    activity = confirmed_activity(group, alice, bob)
    free(carol)
    respond_and_replan(activity, carol, True, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert (event.start_at, event.end_at) == (dt(9), dt(11))  # not moved
    assert set(event.participants.values_list("user_id", flat=True)) == {alice.pk, bob.pk, carol.pk}
    assert event.participants.get(user=carol).confirmed is True
    activity.refresh_from_db()
    assert activity.status == Activity.Status.CONFIRMED
    assert any("Tu vari piedalīties" in m for m in messages_of(carol))


def test_confirmations_of_others_are_kept(group, alice, bob, carol):
    activity = confirmed_activity(group, alice, bob)
    free(carol)
    respond_and_replan(activity, carol, True, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    assert all(p.confirmed is True for p in event.participants.all())


def test_late_joiner_who_is_busy_is_told_once(group, alice, bob, carol):
    activity = confirmed_activity(group, alice, bob)
    free(carol, 12, 13)  # does not cover 9-11
    respond_and_replan(activity, carol, True, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert carol.pk not in event.participants.values_list("user_id", flat=True)
    told = [m for m in messages_of(carol) if "neder" in m]
    assert len(told) == 1
    recalculate_group(group, now=NOW)  # later recalculations stay silent
    assert len([m for m in messages_of(carol) if "neder" in m]) == 1


def test_joiner_is_added_when_he_becomes_free_later(group, alice, bob, carol):
    activity = confirmed_activity(group, alice, bob)
    respond_and_replan(activity, carol, True, now=NOW)  # carol has no free time
    event = ScheduledEvent.objects.get(activity=activity)
    assert event.participants.count() == 2

    free(carol)
    recalculate_group(group, now=NOW)
    assert event.participants.filter(user=carol, confirmed=True).exists()
    assert any("Tu vari piedalīties" in m for m in messages_of(carol))


def test_new_interest_in_unconfirmed_activity_is_told_when_time_does_not_fit(group, alice, bob, carol):
    free(alice)
    free(bob)
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    free(carol, 12, 13)
    respond_and_replan(activity, carol, True, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert (event.start_at, event.end_at) == (dt(9), dt(11))
    assert any("neder" in m for m in messages_of(carol))
    recalculate_group(group, now=NOW)
    assert len([m for m in messages_of(carol) if "neder" in m]) == 1


def test_joining_confirmed_time_moves_unconfirmed_plan_in_other_group(group, alice, bob, carol):
    dave = get_user_model().objects.create_user("dave", password="test12345")
    activity = confirmed_activity(group, alice, bob)
    free(carol)
    free(dave)
    other_group = create_group("Kolēģi", carol)
    join_group(dave, other_group.invite_code)
    other = create_activity(other_group, carol, "Kafija", "", 60, 2)
    respond(other, dave, True)
    recalculate_group(other_group, now=NOW)
    assert ScheduledEvent.objects.get(activity=other).start_at == dt(9)

    respond_and_replan(activity, carol, True, now=NOW)

    # carol is now busy 9-11, so the coffee moves to the first free hour
    assert ScheduledEvent.objects.get(activity=other).start_at == dt(11)


@pytest.mark.django_db
def test_view_lets_late_member_join_confirmed_activity(client, group, alice, bob, carol):
    start = (dj_timezone.now() + timedelta(days=2)).replace(hour=9, minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=4)
    for user in (alice, bob, carol):
        AvailabilitySlot.objects.create(user=user, start_at=start, end_at=end)
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    respond(activity, bob, True)
    recalculate_group(group)
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice)
    confirm_event(event, bob)

    client.force_login(carol)
    response = client.post(reverse("activities:respond", args=[activity.pk]), {"interested": "1"})
    assert response.status_code == 302
    event.refresh_from_db()
    assert event.participants.filter(user=carol, confirmed=True).exists()