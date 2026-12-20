from datetime import time

import pytest
from availability.models import RecurringAvailability
from availability.services import InvalidRule, add_rule, delete_rule


def test_add_rule_creates_rule(alice):
    rule = add_rule(alice, 1, time(18), time(22))
    assert (rule.weekday, rule.start_time, rule.end_time) == (1, time(18), time(22))


def test_overlapping_rules_are_merged(alice):
    add_rule(alice, 1, time(18), time(20))
    add_rule(alice, 1, time(19), time(22))
    rules = RecurringAvailability.objects.filter(user=alice)
    assert rules.count() == 1
    assert (rules[0].start_time, rules[0].end_time) == (time(18), time(22))


def test_adjacent_rules_are_merged(alice):
    add_rule(alice, 1, time(18), time(20))
    add_rule(alice, 1, time(20), time(22))
    assert RecurringAvailability.objects.filter(user=alice).count() == 1


def test_rules_on_different_weekdays_stay_separate(alice):
    add_rule(alice, 1, time(18), time(20))
    add_rule(alice, 2, time(18), time(20))
    assert RecurringAvailability.objects.filter(user=alice).count() == 2


def test_end_not_after_start_raises(alice):
    with pytest.raises(InvalidRule):
        add_rule(alice, 1, time(20), time(18))


def test_invalid_weekday_raises(alice):
    with pytest.raises(InvalidRule):
        add_rule(alice, 7, time(18), time(20))


def test_delete_own_rule(alice):
    rule = add_rule(alice, 1, time(18), time(20))
    assert delete_rule(alice, rule.pk) is True
    assert RecurringAvailability.objects.count() == 0


def test_cannot_delete_other_users_rule(alice, bob):
    rule = add_rule(alice, 1, time(18), time(20))
    assert delete_rule(bob, rule.pk) is False
    assert RecurringAvailability.objects.count() == 1


