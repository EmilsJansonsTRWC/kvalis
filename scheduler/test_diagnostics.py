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


def test_blocker_is_the_user_whose_removal_makes_it_possible():
    availability = {
        1: [(dt(9), dt(13))],
        2: [(dt(9), dt(13))],
        3: [(dt(15), dt(16))],
    }
    result = diagnose(req(1, {1, 2, 3}), availability)
    assert result.blockers == {3: (dt(9), dt(10))}


def test_no_blockers_when_minimum_participants_would_not_be_met():
    availability = {1: [(dt(9), dt(10))], 2: [(dt(12), dt(13))]}
    result = diagnose(req(1, {1, 2}), availability)
    assert result.blockers == {}


def test_longest_common_window_and_shortfall():
    availability = {1: [(dt(9), dt(13))], 2: [(dt(11), dt(14))]}
    result = diagnose(req(3, {1, 2}), availability)
    assert result.longest_common == timedelta(hours=2)
    assert result.shortfall == timedelta(hours=1)


def test_shortfall_is_zero_when_activity_fits():
    availability = {1: [(dt(9), dt(13))], 2: [(dt(9), dt(13))]}
    result = diagnose(req(2, {1, 2}), availability)
    assert result.shortfall == timedelta(0)


def test_no_common_time_gives_zero_longest_window():
    availability = {1: [(dt(9), dt(10))], 2: [(dt(12), dt(13))]}
    assert diagnose(req(1, {1, 2}), availability).longest_common == timedelta(0)