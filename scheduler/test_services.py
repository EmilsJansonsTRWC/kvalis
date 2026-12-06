from datetime import datetime, timezone

import pytest

from activities.models import Activity, ActivityResponse
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.models import ScheduledEvent
from scheduler.services import (
    NotParticipant,
    NotPending,
    confirm_event,
    decline_event,
    recalculate_group,
)

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def free(user, start=9, end=13, day=10):
    AvailabilitySlot.objects.create(
        user=user, start_at=dt(start, day), end_at=dt(end, day)
    )


def make_activity(group, user, hours=2, title="Boulings", min_participants=2):
    return create_activity(group, user, title, "", hours * 60, min_participants)


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


def test_recalculate_schedules_activity(group, alice, bob):
    free(alice)
    free(bob)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()
    event = ScheduledEvent.objects.get(activity=activity)
    assert (event.start_at, event.end_at) == (dt(9), dt(11))
    assert activity.status == Activity.Status.SCHEDULED
    assert event.participants.count() == 2
    assert all(p.confirmed is None for p in event.participants.all())


def test_no_common_time_marks_unschedulable(group, alice, bob):
    free(alice, 9, 10)
    free(bob, 12, 13)
    activity = make_activity(group, alice, hours=1)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.UNSCHEDULABLE
    assert not ScheduledEvent.objects.filter(activity=activity).exists()


def test_too_few_interested_stays_proposed(group, alice):
    free(alice)
    activity = make_activity(group, alice)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.PROPOSED


def test_recalculation_keeps_confirmations_when_time_unchanged(group, alice, bob):
    free(alice)
    free(bob)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    confirm_event(ScheduledEvent.objects.get(activity=activity), alice)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    assert event.participants.get(user=alice).confirmed is True


def test_changed_time_resets_confirmations(group, alice, bob):
    free(alice)
    free(bob)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    confirm_event(ScheduledEvent.objects.get(activity=activity), alice)

    AvailabilitySlot.objects.filter(user=alice).delete()
    free(alice, start=10)
    recalculate_group(group, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert (event.start_at, event.end_at) == (dt(10), dt(12))
    assert all(p.confirmed is None for p in event.participants.all())


def test_all_confirmations_mark_activity_confirmed(group, alice, bob):
    free(alice)
    free(bob)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.SCHEDULED
    confirm_event(event, bob)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.CONFIRMED


def test_confirmed_activity_is_not_moved_and_blocks_time(group, alice, bob):
    free(alice)
    free(bob)
    first = make_activity(group, alice)
    respond(first, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=first)
    confirm_event(event, alice)
    confirm_event(event, bob)

    second = make_activity(group, alice, hours=1, title="Kafija")
    respond(second, bob, True)
    recalculate_group(group, now=NOW)

    second_event = ScheduledEvent.objects.get(activity=second)
    assert (second_event.start_at, second_event.end_at) == (dt(11), dt(12))
    first.refresh_from_db()
    assert first.status == Activity.Status.CONFIRMED


def test_decline_removes_participant_and_replans(group, alice, bob, carol):
    for user in (alice, bob, carol):
        free(user)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    assert event.participants.count() == 3

    decline_event(event, carol, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert set(event.participants.values_list("user_id", flat=True)) == {
        alice.pk,
        bob.pk,
    }
    assert ActivityResponse.objects.get(activity=activity, user=carol).interested is False
    activity.refresh_from_db()
    assert activity.status == Activity.Status.SCHEDULED


def test_non_participant_cannot_confirm(group, alice, bob, carol):
    free(alice)
    free(bob)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    with pytest.raises(NotParticipant):
        confirm_event(event, carol)


def test_cannot_confirm_after_activity_is_confirmed(group, alice, bob):
    free(alice)
    free(bob)
    activity = make_activity(group, alice)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice)
    confirm_event(event, bob)
    with pytest.raises(NotPending):
        confirm_event(event, alice)


def test_confirmed_event_in_other_group_blocks_time(alice, bob, carol):
    group1 = create_group("A", alice)
    join_group(bob, group1.invite_code)
    group2 = create_group("B", alice)
    join_group(carol, group2.invite_code)
    for user in (alice, bob, carol):
        free(user)

    first = make_activity(group1, alice)
    respond(first, bob, True)
    recalculate_group(group1, now=NOW)
    event = ScheduledEvent.objects.get(activity=first)
    confirm_event(event, alice)
    confirm_event(event, bob)

    second = make_activity(group2, alice, hours=1, title="Kafija")
    respond(second, carol, True)
    recalculate_group(group2, now=NOW)

    second_event = ScheduledEvent.objects.get(activity=second)
    assert (second_event.start_at, second_event.end_at) == (dt(11), dt(12))