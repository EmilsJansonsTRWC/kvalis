from datetime import datetime, timedelta, timezone

from scheduler.core import ActivityRequest, schedule


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


WINDOW = (dt(0, 1), dt(0, 28))


def req(activity_id, hours, users, min_participants=2):
    return ActivityRequest(
        id=activity_id,
        duration=timedelta(hours=hours),
        participants=frozenset(users),
        min_participants=min_participants,
    )


def free(*users, start=9, end=13, day=10):
    """Visi norādītie lietotāji ir brīvi vienā un tajā pašā laikā."""
    return {user: [(dt(start, day), dt(end, day))] for user in users}


def test_single_activity_gets_earliest_slot():
    result = schedule([req(1, 2, {1, 2})], free(1, 2), WINDOW)
    assert (result[1].start, result[1].end) == (dt(9), dt(11))


def test_no_common_time_is_unschedulable():
    availability = {1: [(dt(9), dt(10))], 2: [(dt(12), dt(13))]}
    assert schedule([req(1, 1, {1, 2})], availability, WINDOW) == {}


def test_too_few_participants_is_unschedulable():
    assert schedule([req(1, 1, {1}, min_participants=2)], free(1), WINDOW) == {}


def test_duration_longer_than_window_is_unschedulable():
    assert schedule([req(1, 5, {1, 2})], free(1, 2), WINDOW) == {}


def test_shorter_activity_goes_first_when_it_finishes_earlier():
    requests = [req(1, 3, {1, 2}), req(2, 1, {1, 2})]
    result = schedule(requests, free(1, 2), WINDOW)
    assert (result[2].start, result[2].end) == (dt(9), dt(10))
    assert (result[1].start, result[1].end) == (dt(10), dt(13))


def test_activities_with_different_people_run_simultaneously():
    availability = {**free(1, 2), **free(3, 4)}
    result = schedule([req(1, 2, {1, 2}), req(2, 2, {3, 4})], availability, WINDOW)
    assert result[1].start == result[2].start == dt(9)


def test_shared_person_cannot_attend_two_activities_at_once():
    availability = free(1, 2, 3)
    result = schedule([req(1, 2, {1, 2}), req(2, 2, {1, 3})], availability, WINDOW)
    assert (result[1].start, result[1].end) == (dt(9), dt(11))
    assert (result[2].start, result[2].end) == (dt(11), dt(13))


def test_availability_before_window_is_ignored():
    availability = free(1, 2, day=1)  # pirms horizonta
    window = (dt(0, 5), dt(0, 20))
    assert schedule([req(1, 1, {1, 2})], availability, window) == {}


def test_user_without_availability_blocks_activity():
    result = schedule([req(1, 1, {1, 2})], free(1), WINDOW)
    assert result == {}