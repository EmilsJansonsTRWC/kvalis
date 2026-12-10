from datetime import datetime, timedelta, timezone

from scheduler.core import ActivityRequest
from scheduler.diagnostics import diagnose


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def req(hours, users, min_participants=2):
    return ActivityRequest(
        id=1,
        duration=timedelta(hours=hours),
        participants=frozenset(users),
        min_participants=min_participants,
    )


def test_user_without_availability_is_reported():
    availability = {1: [(dt(9), dt(13))], 2: []}
    result = diagnose(req(1, {1, 2}), availability)
    assert result.no_availability == frozenset({2})


def test_user_missing_from_availability_is_reported():
    result = diagnose(req(1, {1, 2}), {1: [(dt(9), dt(13))]})
    assert result.no_availability == frozenset({2})


def test_best_attendance_and_absent_user():
    availability = {
        1: [(dt(9), dt(13))],
        2: [(dt(9), dt(13))],
        3: [(dt(15), dt(16))],
    }
    result = diagnose(req(1, {1, 2, 3}, min_participants=3), availability)
    assert result.best_attendance == 2
    assert result.best_start == dt(9)
    assert result.best_end == dt(10)
    assert result.attendees == frozenset({1, 2})
    assert result.absent == frozenset({3})
    assert result.shortfall == 1


def test_nobody_available_gives_no_best_slot():
    result = diagnose(req(1, {1, 2}), {})
    assert result.best_attendance == 0
    assert result.best_start is None
    assert result.absent == frozenset({1, 2})


def test_shortfall_is_zero_when_minimum_is_met():
    availability = {1: [(dt(9), dt(13))], 2: [(dt(9), dt(13))]}
    assert diagnose(req(1, {1, 2}), availability).shortfall == 0


def test_interval_shorter_than_duration_does_not_count():
    availability = {1: [(dt(9), dt(10))], 2: [(dt(9), dt(10))]}
    result = diagnose(req(3, {1, 2}), availability)
    assert result.best_attendance == 0