from datetime import datetime, timezone

import pytest
from django.contrib.auth import get_user_model

from availability.models import AvailabilitySlot
from availability.services import InvalidSlot, add_slot, delete_slot

User = get_user_model()
NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(day, hour):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


@pytest.fixture
def alice(db):
    return User.objects.create_user("alice", password="test12345")


@pytest.fixture
def bob(db):
    return User.objects.create_user("bob", password="test12345")


def test_add_slot_creates_interval(alice):
    slot = add_slot(alice, dt(10, 9), dt(10, 12), now=NOW)
    assert (slot.start_at, slot.end_at) == (dt(10, 9), dt(10, 12))


def test_overlapping_slots_are_merged(alice):
    add_slot(alice, dt(10, 9), dt(10, 12), now=NOW)
    add_slot(alice, dt(10, 11), dt(10, 14), now=NOW)
    slots = AvailabilitySlot.objects.filter(user=alice)
    assert slots.count() == 1
    assert (slots[0].start_at, slots[0].end_at) == (dt(10, 9), dt(10, 14))


def test_adjacent_slots_are_merged(alice):
    add_slot(alice, dt(10, 9), dt(10, 12), now=NOW)
    add_slot(alice, dt(10, 12), dt(10, 14), now=NOW)
    assert AvailabilitySlot.objects.filter(user=alice).count() == 1


def test_new_slot_can_bridge_two_existing_slots(alice):
    add_slot(alice, dt(10, 9), dt(10, 10), now=NOW)
    add_slot(alice, dt(10, 13), dt(10, 14), now=NOW)
    add_slot(alice, dt(10, 10), dt(10, 13), now=NOW)
    slots = AvailabilitySlot.objects.filter(user=alice)
    assert slots.count() == 1
    assert (slots[0].start_at, slots[0].end_at) == (dt(10, 9), dt(10, 14))


def test_separate_slots_stay_separate(alice):
    add_slot(alice, dt(10, 9), dt(10, 10), now=NOW)
    add_slot(alice, dt(10, 12), dt(10, 13), now=NOW)
    assert AvailabilitySlot.objects.filter(user=alice).count() == 2


def test_other_users_slots_are_not_merged(alice, bob):
    add_slot(alice, dt(10, 9), dt(10, 12), now=NOW)
    add_slot(bob, dt(10, 11), dt(10, 14), now=NOW)
    assert AvailabilitySlot.objects.count() == 2


def test_end_before_start_raises(alice):
    with pytest.raises(InvalidSlot):
        add_slot(alice, dt(10, 12), dt(10, 9), now=NOW)


def test_slot_in_the_past_raises(alice):
    with pytest.raises(InvalidSlot):
        add_slot(alice, dt(1, 0), dt(1, 0).replace(hour=0, minute=0), now=NOW)
    with pytest.raises(InvalidSlot):
        add_slot(
            alice,
            datetime(2029, 12, 30, 9, tzinfo=timezone.utc),
            datetime(2029, 12, 30, 12, tzinfo=timezone.utc),
            now=NOW,
        )


def test_delete_own_slot(alice):
    slot = add_slot(alice, dt(10, 9), dt(10, 12), now=NOW)
    assert delete_slot(alice, slot.pk) is True
    assert AvailabilitySlot.objects.count() == 0


def test_cannot_delete_other_users_slot(alice, bob):
    slot = add_slot(alice, dt(10, 9), dt(10, 12), now=NOW)
    assert delete_slot(bob, slot.pk) is False
    assert AvailabilitySlot.objects.count() == 1