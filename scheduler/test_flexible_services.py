from datetime import datetime, timezone

import pytest

from activities.models import Activity
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from notifications.models import Notification
from scheduler.models import ScheduledEvent
from scheduler.services import confirm_event, recalculate_group, schedule_overview

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def free(user, start, end):
    AvailabilitySlot.objects.create(user=user, start_at=dt(start), end_at=dt(end))


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


@pytest.fixture
def scheduled(group, alice, bob, carol):
    """Trīs ieinteresētie, minimums 2; carol ir brīva tikai citā laikā."""
    free(alice, 9, 13)
    free(bob, 9, 13)
    free(carol, 15, 16)
    activity = create_activity(group, alice, "Boulings", "", 60, 2)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    return activity


def test_event_contains_only_attendees(scheduled, alice, bob):
    event = ScheduledEvent.objects.get(activity=scheduled)
    assert event.start_at == dt(9)
    users = set(event.participants.values_list("user_id", flat=True))
    assert users == {alice.pk, bob.pk}


def test_user_who_cannot_attend_is_notified(scheduled, carol):
    notes = Notification.objects.filter(user=carol)
    assert notes.count() == 1
    assert "neder" in notes[0].message


def test_only_attendees_must_confirm(scheduled, alice, bob):
    event = ScheduledEvent.objects.get(activity=scheduled)
    confirm_event(event, alice)
    confirm_event(event, bob)
    scheduled.refresh_from_db()
    assert scheduled.status == Activity.Status.CONFIRMED


def test_overview_lists_users_who_cannot_attend(scheduled, group, alice, carol):
    items = schedule_overview(group, alice, now=NOW)
    assert [u.pk for u in items[0]["missing"]] == [carol.pk]


def test_user_losing_availability_is_removed_and_notified(group, alice, bob, carol):
    for user in (alice, bob, carol):
        free(user, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, 2)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)

    AvailabilitySlot.objects.filter(user=carol).delete()
    recalculate_group(group, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert carol.pk not in set(event.participants.values_list("user_id", flat=True))
    assert Notification.objects.filter(
        user=carol, message__contains="vairs nevari"
    ).exists()