from datetime import datetime, timedelta, timezone

from scheduler.core import ActivityRequest, find_best_slot, schedule

HOUR = timedelta(hours=1)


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


def free(users, start, end, day=10):
    return {user: [(dt(start, day), dt(end, day))] for user in users}


def test_find_best_slot_without_availability_returns_none():
    assert find_best_slot({1, 2}, HOUR, {}) is None


def test_find_best_slot_ignores_intervals_shorter_than_duration():
    assert find_best_slot({1}, 2 * HOUR, {1: [(dt(9), dt(10))]}) is None


def test_find_best_slot_picks_overlap_of_most_users():
    availability = {
        1: [(dt(9), dt(13))],
        2: [(dt(11), dt(14))],
        3: [(dt(15), dt(16))],
    }
    start, attendees = find_best_slot({1, 2, 3}, HOUR, availability)
    assert start == dt(11)
    assert attendees == frozenset({1, 2})


def test_find_best_slot_prefers_earliest_among_equal():
    slots = [(dt(9), dt(10)), (dt(15), dt(16))]
    start, attendees = find_best_slot({1, 2}, HOUR, {1: slots, 2: slots})
    assert start == dt(9)
    assert attendees == frozenset({1, 2})


def test_overlapping_intervals_fit_together_at_the_shared_hour():
    availability = {1: [(dt(9), dt(11))], 2: [(dt(10), dt(12))]}
    start, attendees = find_best_slot({1, 2}, HOUR, availability)
    assert (start, attendees) == (dt(10), frozenset({1, 2}))


def test_adjacent_availability_does_not_fit_together():
    availability = {1: [(dt(9), dt(10))], 2: [(dt(10), dt(11))]}
    start, attendees = find_best_slot({1, 2}, HOUR, availability)
    assert start == dt(9)
    assert len(attendees) == 1


def test_activity_is_scheduled_with_subset_when_minimum_is_met():
    availability = {**free({1, 2, 3}, 9, 13), **free({4}, 15, 16)}
    result = schedule([req(1, 1, {1, 2, 3, 4}, min_participants=3)], availability, WINDOW)
    assert result[1].participants == frozenset({1, 2, 3})
    assert result[1].start == dt(9)


def test_activity_below_minimum_is_not_scheduled():
    availability = {**free({1, 2}, 9, 13), **free({3}, 15, 16)}
    assert schedule([req(1, 1, {1, 2, 3}, min_participants=3)], availability, WINDOW) == {}


def test_later_slot_with_more_attendees_is_chosen():
    both_days = [(dt(9, 10), dt(10, 10)), (dt(9, 11), dt(10, 11))]
    availability = {1: both_days, 2: both_days, 3: [(dt(9, 11), dt(10, 11))]}
    result = schedule([req(1, 1, {1, 2, 3})], availability, WINDOW)
    assert result[1].start == dt(9, 11)
    assert result[1].participants == frozenset({1, 2, 3})


def test_non_attending_participant_stays_free_for_other_activities():
    availability = {**free({1, 2}, 9, 11), **free({3, 4}, 15, 16)}
    result = schedule([req(1, 2, {1, 2, 3}), req(2, 1, {3, 4})], availability, WINDOW)
    assert result[1].participants == frozenset({1, 2})
    assert result[2].participants == frozenset({3, 4})
    assert result[2].start == dt(15)