from datetime import date, datetime, time, timezone

from availability.grid import rules_to_cells
from availability.models import AvailabilitySlot, RecurringAvailability
from availability.services import (
    InvalidRule,
    add_rule,
    set_week_availability,
    set_weekly_rules,
)
from availability.week import free_intervals, one_off_intervals, rule_intervals

import pytest

UTC = timezone.utc
MONDAY = date(2035, 1, 8)  # a Monday in the future


def utc(day, hour, minute=0):
    return datetime(2035, 1, day, hour, minute, tzinfo=UTC)


NOW = datetime(2030, 1, 1, tzinfo=UTC)
WINDOW = (utc(1, 0), utc(15, 0))


def slots(user):
    return [(s.start_at, s.end_at) for s in AvailabilitySlot.objects.filter(user=user)]


def test_free_intervals_combines_slots_and_weekly_rules(alice, bob):
    AvailabilitySlot.objects.create(user=alice, start_at=utc(3, 9), end_at=utc(3, 11))
    AvailabilitySlot.objects.create(user=bob, start_at=utc(4, 9), end_at=utc(4, 11))
    add_rule(alice, 1, time(18), time(22))  # Tuesday 18:00-22:00 in Riga
    result = free_intervals(alice, WINDOW)
    in_utc = [(s.astimezone(UTC), e.astimezone(UTC)) for s, e in result]
    assert in_utc == [
        (utc(2, 16), utc(2, 20)),
        (utc(3, 9), utc(3, 11)),
        (utc(9, 16), utc(9, 20)),
    ]


def test_one_off_and_rule_intervals_are_separate(alice):
    AvailabilitySlot.objects.create(user=alice, start_at=utc(3, 9), end_at=utc(3, 11))
    add_rule(alice, 1, time(18), time(22))
    assert one_off_intervals(alice, WINDOW) == [(utc(3, 9), utc(3, 11))]
    assert len(rule_intervals(alice, WINDOW)) == 2


def test_free_intervals_exclude_slots_outside_the_window(alice):
    AvailabilitySlot.objects.create(
        user=alice, start_at=datetime(2035, 2, 1, 9, tzinfo=UTC), end_at=datetime(2035, 2, 1, 11, tzinfo=UTC)
    )
    assert free_intervals(alice, WINDOW) == []


def test_set_week_creates_one_slot_for_adjacent_cells(alice):
    set_week_availability(alice, MONDAY, {(0, 36), (0, 37), (0, 38)}, now=NOW)
    assert slots(alice) == [(utc(8, 16), utc(8, 17, 30))]


def test_set_week_replaces_the_slots_of_that_week(alice):
    AvailabilitySlot.objects.create(user=alice, start_at=utc(10, 16), end_at=utc(10, 18))
    set_week_availability(alice, MONDAY, {(0, 36)}, now=NOW)
    assert slots(alice) == [(utc(8, 16), utc(8, 16, 30))]


def test_set_week_without_cells_clears_the_week(alice):
    AvailabilitySlot.objects.create(user=alice, start_at=utc(10, 16), end_at=utc(10, 18))
    set_week_availability(alice, MONDAY, set(), now=NOW)
    assert slots(alice) == []


def test_set_week_keeps_free_time_outside_the_week(alice):
    # A slot that starts in the previous week and ends on Monday morning.
    AvailabilitySlot.objects.create(user=alice, start_at=utc(5, 12), end_at=utc(8, 10))
    set_week_availability(alice, MONDAY, {(0, 36)}, now=NOW)
    assert slots(alice) == [(utc(5, 12), utc(7, 22)), (utc(8, 16), utc(8, 16, 30))]


def test_other_users_are_not_touched(alice, bob):
    AvailabilitySlot.objects.create(user=bob, start_at=utc(10, 16), end_at=utc(10, 18))
    set_week_availability(alice, MONDAY, {(0, 36)}, now=NOW)
    assert len(slots(bob)) == 1


def test_past_cells_are_not_changed(alice):
    now = utc(10, 12)  # Wednesday 14:00 in Riga
    AvailabilitySlot.objects.create(user=alice, start_at=utc(8, 16), end_at=utc(8, 17))  # Monday, past
    set_week_availability(alice, MONDAY, {(1, 36), (4, 36)}, now=now)  # Tuesday is past, Friday is not
    assert (utc(8, 16), utc(8, 17)) in slots(alice)
    assert (utc(12, 16), utc(12, 16, 30)) in slots(alice)
    assert (utc(9, 16), utc(9, 16, 30)) not in slots(alice)


def test_repeat_copies_the_week_to_the_following_weeks(alice):
    set_week_availability(alice, MONDAY, {(0, 36)}, now=NOW, repeat_weeks=2)
    assert slots(alice) == [
        (utc(8, 16), utc(8, 16, 30)),
        (utc(15, 16), utc(15, 16, 30)),
        (utc(22, 16), utc(22, 16, 30)),
    ]


def test_set_weekly_rules_replaces_all_rules(alice):
    add_rule(alice, 3, time(9), time(10))
    set_weekly_rules(alice, {(1, 36), (1, 37)})
    rules = list(RecurringAvailability.objects.filter(user=alice))
    assert [(r.weekday, r.start_time, r.end_time) for r in rules] == [(1, time(18), time(19))]
    set_weekly_rules(alice, set())
    assert RecurringAvailability.objects.filter(user=alice).count() == 0


def test_rule_until_midnight_is_stored_and_read_back(alice):
    set_weekly_rules(alice, {(4, 46), (4, 47)})
    rule = RecurringAvailability.objects.get(user=alice)
    assert (rule.start_time, rule.end_time) == (time(23), time(0))
    assert rules_to_cells([(rule.weekday, rule.start_time, rule.end_time)]) == {(4, 46), (4, 47)}


def test_add_rule_accepts_the_end_of_the_day(alice):
    add_rule(alice, 1, time(20), time(22))
    rule = add_rule(alice, 1, time(22), time(0))
    assert (rule.start_time, rule.end_time) == (time(20), time(0))
    assert RecurringAvailability.objects.filter(user=alice).count() == 1


def test_rule_ending_before_it_starts_is_still_rejected(alice):
    with pytest.raises(InvalidRule):
        add_rule(alice, 1, time(20), time(18))