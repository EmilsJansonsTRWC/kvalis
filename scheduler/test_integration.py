from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from availability.services import add_rule
from groups.services import create_group, join_group, remove_member
from scheduler.models import ScheduledEvent
from scheduler.services import recalculate_group

RIGA = ZoneInfo("Europe/Riga")
NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)  # otrdiena


def test_recurring_rules_are_used_by_planner(alice, bob):
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    add_rule(alice, 1, time(18), time(22))
    add_rule(bob, 1, time(18), time(22))
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    respond(activity, bob, True)

    recalculate_group(group, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert event.start_at == datetime(2030, 1, 1, 18, 0, tzinfo=RIGA)
    assert event.end_at == datetime(2030, 1, 1, 20, 0, tzinfo=RIGA)


def test_removed_member_is_dropped_from_event(alice, bob, carol):
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    join_group(carol, group.invite_code)
    for user in (alice, bob, carol):
        AvailabilitySlot.objects.create(
            user=user,
            start_at=datetime(2030, 1, 10, 9, tzinfo=timezone.utc),
            end_at=datetime(2030, 1, 10, 13, tzinfo=timezone.utc),
        )
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    event = ScheduledEvent.objects.get(activity=activity)
    assert event.participants.count() == 3

    remove_member(group, alice, carol)
    recalculate_group(group, now=NOW)

    event = ScheduledEvent.objects.get(activity=activity)
    assert set(event.participants.values_list("user_id", flat=True)) == {
        alice.pk,
        bob.pk,
    }