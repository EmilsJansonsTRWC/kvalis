from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from scheduler.calendar_grid import PlannedEvent, build_calendar_week
from scheduler.conflicts import find_conflicts
from scheduler.core import (
    ActivityRequest,
    find_best_slot,
    find_first_slot,
    find_top_slots,
    schedule,
)

UTC = timezone.utc
HOUR = timedelta(hours=1)
RIGA = ZoneInfo("Europe/Riga")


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


def availability():
    # Day 10: users 1 and 2 are free 09-13; day 12: users 1, 2 and 3 are free 09-13.
    return {
        1: [(dt(9, 10), dt(13, 10)), (dt(9, 12), dt(13, 12))],
        2: [(dt(9, 10), dt(13, 10)), (dt(9, 12), dt(13, 12))],
        3: [(dt(9, 12), dt(13, 12))],
    }


def test_first_slot_is_the_earliest_start_with_enough_people():
    start, attendees = find_first_slot({1, 2, 3}, HOUR, availability(), 2)
    assert start == dt(9, 10) and attendees == frozenset({1, 2})


def test_first_slot_needs_the_minimum():
    start, _ = find_first_slot({1, 2, 3}, HOUR, availability(), 3)
    assert start == dt(9, 12)


def test_first_slot_is_none_when_the_minimum_is_never_reached():
    assert find_first_slot({1, 2, 3}, HOUR, availability(), 4) is None


def test_first_slot_respects_the_required_user():
    data = {
        1: [(dt(12, 10), dt(13, 10))],
        2: [(dt(9, 10), dt(13, 10))],
        3: [(dt(9, 10), dt(13, 10))],
    }
    start, attendees = find_first_slot({1, 2, 3}, HOUR, data, 2, required={1})
    assert start == dt(12, 10) and 1 in attendees


def test_without_a_waiting_limit_the_biggest_group_wins():
    result = schedule([req(1, 1, {1, 2, 3})], availability(), WINDOW)
    assert result[1].start == dt(9, 12) and len(result[1].participants) == 3


def test_zero_wait_takes_the_first_possible_slot():
    result = schedule([req(1, 1, {1, 2, 3}, max_wait=timedelta(0))], availability(), WINDOW)
    assert result[1].start == dt(9, 10)
    assert result[1].participants == frozenset({1, 2})


def test_a_short_wait_does_not_reach_the_better_slot():
    result = schedule([req(1, 1, {1, 2, 3}, max_wait=timedelta(days=1))], availability(), WINDOW)
    assert result[1].start == dt(9, 10)


def test_a_long_enough_wait_reaches_the_better_slot():
    result = schedule([req(1, 1, {1, 2, 3}, max_wait=timedelta(days=2))], availability(), WINDOW)
    assert result[1].start == dt(9, 12)


def test_wait_with_an_unreachable_minimum_gives_no_slot():
    request = req(1, 1, {1, 2, 3}, min_p=4, max_wait=timedelta(days=5))
    assert schedule([request], availability(), WINDOW) == {}


def test_start_between_limits_the_search():
    result = find_best_slot(
        {1, 2, 3}, HOUR, availability(), start_between=(dt(0, 10), dt(23, 10))
    )
    assert result[0] == dt(9, 10)


def test_top_slots_best_attendance_first():
    slots = find_top_slots({1, 2, 3}, HOUR, availability(), count=3)
    assert slots[0][0] == dt(9, 12) and len(slots[0][1]) == 3
    # The last possible start of the same day is a second, separate option.
    assert slots[1][0] == dt(12, 12) and len(slots[1][1]) == 3
    assert slots[2][0] == dt(9, 10) and len(slots[2][1]) == 2


def test_top_slots_are_separated():
    data = {1: [(dt(9), dt(13))], 2: [(dt(9), dt(13))]}
    slots = find_top_slots({1, 2}, HOUR, data, count=5, min_gap=timedelta(hours=1))
    starts = [start for start, _ in slots]
    assert all(abs(a - b) >= HOUR for a in starts for b in starts if a != b)
    assert starts[0] == dt(9)


def test_top_slots_respect_count_and_required():
    data = {1: [(dt(15), dt(16))], 2: [(dt(9), dt(13))], 3: [(dt(9), dt(13))]}
    assert find_top_slots({1, 2, 3}, HOUR, data, count=2, required={1}) == [(dt(15), frozenset({1}))]


def test_top_slots_are_empty_without_availability():
    assert find_top_slots({1, 2}, HOUR, {}) == []


def test_top_slots_respect_the_allowed_window():
    data = {1: [(dt(9), dt(20))], 2: [(dt(9), dt(20))]}
    slots = find_top_slots({1, 2}, HOUR, data, allowed=((dt(14), dt(16)),), count=3)
    assert slots and all(dt(14) <= start <= dt(15) for start, _ in slots)


def event(event_id, start, end):
    return PlannedEvent(event_id, f"E{event_id}", "G", "scheduled", start, end)


def test_overlapping_events_conflict():
    assert find_conflicts([event(1, dt(9), dt(11)), event(2, dt(10), dt(12))]) != []


def test_touching_events_do_not_conflict():
    assert find_conflicts([event(1, dt(9), dt(10)), event(2, dt(10), dt(11))]) == []


def test_conflicts_do_not_depend_on_the_input_order():
    pairs = find_conflicts(
        [event(2, dt(10), dt(12)), event(1, dt(9), dt(11)), event(3, dt(15), dt(16))]
    )
    assert [(a.event_id, b.event_id) for a, b in pairs] == [(1, 2)]


def test_three_overlapping_events_have_three_pairs():
    events = [event(1, dt(9), dt(12)), event(2, dt(10), dt(12)), event(3, dt(11), dt(12))]
    assert len(find_conflicts(events)) == 3


def test_no_events_no_conflicts():
    assert find_conflicts([]) == []


def test_calendar_marks_conflicting_cells():
    first = PlannedEvent(1, "A", "G", "scheduled", dt(16, 7), dt(18, 7))
    second = PlannedEvent(2, "B", "H", "scheduled", dt(17, 7), dt(19, 7))
    rows = build_calendar_week([], [first, second], date(2030, 1, 7), RIGA)
    assert rows[36]["cells"][0]["conflict"] is False  # 18:00 in Riga: only A
    assert rows[38]["cells"][0]["conflict"] is True  # 19:00 in Riga: A and B
    assert rows[42]["cells"][0]["conflict"] is False