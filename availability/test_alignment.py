from datetime import datetime, time, timezone

import pytest

from availability.models import AvailabilitySlot
from availability.services import InvalidRule, InvalidSlot, add_rule, add_slot

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


def dt(hour, minute=0):
    return datetime(2030, 1, 10, hour, minute, tzinfo=timezone.utc)


def test_slot_is_shrunk_to_the_half_hour_grid(alice):
    slot = add_slot(alice, dt(9, 10), dt(11, 50), now=NOW)
    assert (slot.start_at, slot.end_at) == (dt(9, 30), dt(11, 30))


def test_slot_shorter_than_half_an_hour_is_rejected(alice):
    with pytest.raises(InvalidSlot):
        add_slot(alice, dt(9, 10), dt(9, 40), now=NOW)
    assert AvailabilitySlot.objects.count() == 0


def test_rule_must_use_half_hour_precision(alice):
    with pytest.raises(InvalidRule):
        add_rule(alice, 1, time(18, 15), time(20))


def test_rule_with_half_hour_precision_is_accepted(alice):
    rule = add_rule(alice, 1, time(18, 30), time(20))
    assert rule.start_time == time(18, 30)