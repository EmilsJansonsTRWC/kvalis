from datetime import datetime, timezone

import pytest

from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from notifications.models import Notification
from scheduler.models import ScheduledEvent
from scheduler.services import confirm_event, recalculate_group

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def free(user, start=9, end=13):
    AvailabilitySlot.objects.create(user=user, start_at=dt(start), end_at=dt(end))


@pytest.fixture
def planned(alice, bob):
    """Grupa ar vienu saplānotu aktivitāti (alice un bob)."""
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    free(alice)
    free(bob)
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    return group, activity


def test_scheduling_notifies_all_participants(planned, alice, bob):
    for user in (alice, bob):
        notes = Notification.objects.filter(user=user)
        assert notes.count() == 1
        assert "saplānota" in notes[0].message


def test_unchanged_recalculation_sends_nothing_new(planned):
    group, _ = planned
    recalculate_group(group, now=NOW)
    assert Notification.objects.count() == 2


def test_changed_time_notifies_participants(planned, alice):
    group, _ = planned
    AvailabilitySlot.objects.filter(user=alice).delete()
    free(alice, start=10)
    recalculate_group(group, now=NOW)
    assert Notification.objects.filter(message__contains="mainīts").count() == 2


def test_becoming_unschedulable_notifies_participants(planned, alice):
    group, _ = planned
    AvailabilitySlot.objects.filter(user=alice).delete()
    recalculate_group(group, now=NOW)
    assert Notification.objects.filter(message__contains="vairs nevar").count() == 2


def test_full_confirmation_notifies_everyone(planned, alice, bob):
    _, activity = planned
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice)
    assert not Notification.objects.filter(message__contains="apstiprināta").exists()
    confirm_event(event, bob)
    assert Notification.objects.filter(message__contains="apstiprināta").count() == 2


def test_added_participant_is_notified(planned, carol):
    group, activity = planned
    join_group(carol, group.invite_code)
    free(carol)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    notes = Notification.objects.filter(user=carol)
    assert notes.count() == 1
    assert "pievienots" in notes[0].message