from datetime import datetime, timedelta, timezone

import pytest

from activities.models import Activity
from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.core import ActivityRequest, find_best_slot, schedule
from scheduler.models import ScheduledEvent
from scheduler.services import explain_activity, recalculate_group

HOUR = timedelta(hours=1)
NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


WINDOW = (dt(0, 1), dt(0, 28))


def free(users, start, end, day=10):
    return {user: [(dt(start, day), dt(end, day))] for user in users}


def req(activity_id, hours, users, min_participants=2, deadline=None):
    return ActivityRequest(
        id=activity_id,
        duration=timedelta(hours=hours),
        participants=frozenset(users),
        min_participants=min_participants,
        deadline=deadline,
    )


def test_find_best_slot_respects_deadline():
    availability = {1: [(dt(9, 15), dt(13, 15))]}
    assert find_best_slot({1}, HOUR, availability, until=dt(9, 10)) is None


def test_find_best_slot_clips_interval_to_deadline():
    availability = {1: [(dt(9), dt(13))]}
    start, _ = find_best_slot({1}, 2 * HOUR, availability, until=dt(11))
    assert start == dt(9)


def test_activity_longer_than_time_before_deadline_is_not_scheduled():
    availability = free({1, 2}, 9, 13)
    assert schedule([req(1, 3, {1, 2}, deadline=dt(11))], availability, WINDOW) == {}


def test_activity_ending_exactly_at_deadline_is_scheduled():
    availability = free({1, 2}, 9, 13)
    result = schedule([req(1, 2, {1, 2}, deadline=dt(11))], availability, WINDOW)
    assert (result[1].start, result[1].end) == (dt(9), dt(11))


def test_activity_with_deadline_is_planned_before_flexible_one():
    availability = free({1, 2}, 9, 13)
    flexible = req(1, 1, {1, 2})
    urgent = req(2, 3, {1, 2}, deadline=dt(12))
    result = schedule([flexible, urgent], availability, WINDOW)
    assert (result[2].start, result[2].end) == (dt(9), dt(12))
    assert (result[1].start, result[1].end) == (dt(12), dt(13))


def test_earlier_deadline_goes_first():
    availability = free({1, 2}, 9, 13)
    later = req(1, 2, {1, 2}, deadline=dt(13))
    sooner = req(2, 2, {1, 2}, deadline=dt(11))
    result = schedule([later, sooner], availability, WINDOW)
    assert result[2].start == dt(9)
    assert result[1].start == dt(11)


@pytest.fixture
def group(alice, bob):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    return g


def test_deadline_before_free_time_makes_activity_unschedulable(group, alice, bob):
    for user in (alice, bob):
        AvailabilitySlot.objects.create(user=user, start_at=dt(9), end_at=dt(13))
    activity = create_activity(
        group, alice, "Boulings", "", 60, 2, deadline=dt(8), now=NOW
    )
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()

    assert activity.status == Activity.Status.UNSCHEDULABLE
    diagnosis = explain_activity(activity, now=NOW)
    assert diagnosis.deadline == dt(8)
    assert diagnosis.best_attendance == 0


def test_activity_is_scheduled_when_free_time_is_before_deadline(group, alice, bob):
    for user in (alice, bob):
        AvailabilitySlot.objects.create(user=user, start_at=dt(9), end_at=dt(13))
    activity = create_activity(
        group, alice, "Boulings", "", 60, 2, deadline=dt(10), now=NOW
    )
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert (event.start_at, event.end_at) == (dt(9), dt(10))