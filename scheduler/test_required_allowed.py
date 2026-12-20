from datetime import datetime, timedelta, timezone

from scheduler.core import ActivityRequest, find_best_slot, schedule
from scheduler.diagnostics import diagnose

UTC = timezone.utc
HOUR = timedelta(hours=1)


def dt(hour, day=10, minute=0):
    return datetime(2030, 1, day, hour, minute, tzinfo=UTC)


WINDOW = (dt(0, 1), dt(0, 28))


def req(activity_id, hours, users, min_p=2, **kwargs):
    return ActivityRequest(
        id=activity_id,
        duration=timedelta(hours=hours),
        participants=frozenset(users),
        min_participants=min_p,
        **kwargs,
    )


def free(users, start, end, day=10):
    return {user: [(dt(start, day), dt(end, day))] for user in users}


def test_allowed_window_restricts_the_start():
    start, attendees = find_best_slot(
        {1, 2}, HOUR, free({1, 2}, 9, 20), allowed=((dt(14), dt(17)),)
    )
    assert start == dt(14)
    assert attendees == frozenset({1, 2})


def test_allowed_window_shorter_than_duration_gives_no_slot():
    result = find_best_slot(
        {1, 2}, 2 * HOUR, free({1, 2}, 9, 20), allowed=((dt(14), dt(15)),)
    )
    assert result is None


def test_empty_allowed_windows_give_no_slot():
    assert find_best_slot({1, 2}, HOUR, free({1, 2}, 9, 20), allowed=()) is None


def test_schedule_uses_the_allowed_window():
    request = req(1, 2, {1, 2}, allowed=((dt(15), dt(18)),))
    result = schedule([request], free({1, 2}, 9, 20), WINDOW)
    assert (result[1].start, result[1].end) == (dt(15), dt(17))


def test_required_user_must_be_present():
    availability = {1: [(dt(15), dt(16))], 2: [(dt(9), dt(13))], 3: [(dt(9), dt(13))]}
    start, attendees = find_best_slot({1, 2, 3}, HOUR, availability, required={1})
    assert start == dt(15)
    assert attendees == frozenset({1})


def test_without_required_the_bigger_group_wins():
    availability = {1: [(dt(15), dt(16))], 2: [(dt(9), dt(13))], 3: [(dt(9), dt(13))]}
    start, attendees = find_best_slot({1, 2, 3}, HOUR, availability)
    assert start == dt(9)
    assert attendees == frozenset({2, 3})


def test_required_user_is_always_in_the_assignment():
    availability = {
        1: [(dt(12), dt(13))],
        2: [(dt(9), dt(10)), (dt(12), dt(13))],
        3: [(dt(9), dt(10))],
    }
    request = req(1, 1, {1, 2, 3}, min_p=2, required=frozenset({1}))
    result = schedule([request], availability, WINDOW)
    assert result[1].start == dt(12)
    assert result[1].participants == frozenset({1, 2})


def test_required_user_without_time_blocks_the_activity():
    availability = {2: [(dt(9), dt(13))], 3: [(dt(9), dt(13))]}
    request = req(1, 1, {1, 2, 3}, min_p=2, required=frozenset({1}))
    assert schedule([request], availability, WINDOW) == {}


def test_required_user_outside_participants_is_ignored():
    start, attendees = find_best_slot({2, 3}, HOUR, free({2, 3}, 9, 13), required={1})
    assert attendees == frozenset({2, 3})


def test_diagnose_reports_that_the_organizer_blocks():
    availability = {1: [(dt(15), dt(16))], 2: [(dt(9), dt(13))], 3: [(dt(9), dt(13))]}
    request = req(1, 2, {1, 2, 3}, min_p=3, required=frozenset({1}))
    result = diagnose(request, availability)
    assert result.organizer_blocks is True
    assert result.best_attendance == 2
    assert 1 in result.absent


def test_diagnose_without_organizer_problem():
    availability = free({1, 2, 3}, 9, 13)
    availability[3] = [(dt(15), dt(16))]
    request = req(1, 1, {1, 2, 3}, min_p=3, required=frozenset({1}))
    result = diagnose(request, availability)
    assert result.organizer_blocks is False
    assert result.absent == frozenset({3})