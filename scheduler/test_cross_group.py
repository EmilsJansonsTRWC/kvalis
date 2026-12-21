from datetime import datetime, timezone

import pytest
from django.urls import reverse

from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from notifications.models import Notification
from scheduler.models import ScheduledEvent, ScheduledParticipant
from scheduler.services import confirm_event, recalculate_for_users, recalculate_group

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


@pytest.fixture
def two_groups(alice, bob):
    """alice and bob are in two groups; both are free 09-13 on the 10th."""
    first = create_group("Pirmā", alice)
    second = create_group("Otrā", alice)
    for group in (first, second):
        join_group(bob, group.invite_code)
    for user in (alice, bob):
        AvailabilitySlot.objects.create(user=user, start_at=dt(9), end_at=dt(13))
    a = create_activity(first, alice, "A", "", 60, 2, now=NOW)
    b = create_activity(second, alice, "B", "", 60, 2, now=NOW)
    for activity in (a, b):
        respond(activity, bob, True)
    recalculate_group(first, now=NOW)
    recalculate_group(second, now=NOW)
    return a, b


def test_unconfirmed_plans_in_different_groups_overlap(two_groups):
    a, b = two_groups
    assert ScheduledEvent.objects.get(activity=a).start_at == dt(9)
    assert ScheduledEvent.objects.get(activity=b).start_at == dt(9)


def test_confirming_moves_the_conflicting_plan_in_the_other_group(two_groups, alice, bob):
    a, b = two_groups
    event = ScheduledEvent.objects.get(activity=a)
    confirm_event(event, alice, now=NOW)
    confirm_event(event, bob, now=NOW)
    assert ScheduledEvent.objects.get(activity=b).start_at == dt(10)
    assert Notification.objects.filter(user=bob, message__contains="mainīts").exists()


def test_partial_confirmation_does_not_move_anything(two_groups, alice):
    a, b = two_groups
    confirm_event(ScheduledEvent.objects.get(activity=a), alice, now=NOW)
    assert ScheduledEvent.objects.get(activity=b).start_at == dt(9)


def test_recalculate_for_users_covers_every_group_once(two_groups, alice, bob):
    recalculate_for_users([alice.pk, bob.pk], now=NOW)
    assert ScheduledEvent.objects.count() == 2


def test_calendar_page_lists_conflicts(client, two_groups, alice):
    a, b = two_groups
    # The 10th of January 2030 is in the past for the real clock, so build the
    # overlap in the far future instead.
    from datetime import timedelta

    for activity in (a, b):
        ScheduledEvent.objects.filter(activity=activity).delete()
        event = ScheduledEvent.objects.create(
            activity=activity,
            start_at=datetime(2035, 1, 8, 16, tzinfo=timezone.utc),
            end_at=datetime(2035, 1, 8, 17, tzinfo=timezone.utc),
        )
        ScheduledParticipant.objects.create(event=event, user=alice)
    client.force_login(alice)
    response = client.get(reverse("scheduler:calendar"), {"week": "2035-01-08"})
    assert len(response.context["conflicts"]) == 1
    flags = [row["cells"][0]["conflict"] for row in response.context["rows"]]
    assert any(flags)