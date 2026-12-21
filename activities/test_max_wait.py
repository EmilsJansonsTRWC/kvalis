from datetime import datetime, timezone

import pytest
from django.urls import reverse

from activities.models import Activity
from activities.services import (
    InvalidActivity,
    create_activity,
    respond,
    update_activity,
)
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.models import ScheduledEvent
from scheduler.services import alternative_slots, recalculate_group

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def free(user, day):
    AvailabilitySlot.objects.create(user=user, start_at=dt(9, day), end_at=dt(13, day))


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


@pytest.fixture
def setup(group, alice, bob, carol):
    """alice and bob are free on the 10th, all three on the 12th."""
    free(alice, 10)
    free(bob, 10)
    for user in (alice, bob, carol):
        free(user, 12)
    return group


def plan(group, alice, bob, carol, **kwargs):
    activity = create_activity(group, alice, "Boulings", "", 60, 2, now=NOW, **kwargs)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    return activity, ScheduledEvent.objects.get(activity=activity)


def test_waiting_limit_is_saved(group, alice):
    activity = create_activity(group, alice, "X", "", 60, max_wait_days=3, now=NOW)
    assert activity.max_wait_days == 3


@pytest.mark.parametrize("days", [-1, 61])
def test_waiting_limit_must_be_in_range(group, alice, days):
    with pytest.raises(InvalidActivity):
        create_activity(group, alice, "X", "", 60, max_wait_days=days, now=NOW)


def test_without_waiting_limit_the_biggest_group_is_chosen(setup, alice, bob, carol):
    _, event = plan(setup, alice, bob, carol)
    assert event.start_at == dt(9, 12) and event.participants.count() == 3


def test_zero_waiting_days_plans_the_first_possible_time(setup, alice, bob, carol):
    _, event = plan(setup, alice, bob, carol, max_wait_days=0)
    assert event.start_at == dt(9, 10) and event.participants.count() == 2


def test_two_waiting_days_reach_the_better_time(setup, alice, bob, carol):
    _, event = plan(setup, alice, bob, carol, max_wait_days=2)
    assert event.start_at == dt(9, 12)


def test_changing_the_waiting_limit_reschedules(setup, alice, bob, carol):
    activity, _ = plan(setup, alice, bob, carol)
    update_activity(activity, alice, "Boulings", "", 60, 2, max_wait_days=0, now=NOW)
    activity.refresh_from_db()
    assert activity.status == Activity.Status.PROPOSED
    assert not ScheduledEvent.objects.filter(activity=activity).exists()
    recalculate_group(setup, now=NOW)
    assert ScheduledEvent.objects.get(activity=activity).start_at == dt(9, 10)


def test_edit_view_saves_the_waiting_limit(client, setup, alice):
    activity = create_activity(setup, alice, "Boulings", "", 60, 2, now=NOW)
    client.force_login(alice)
    response = client.post(
        reverse("activities:edit", kwargs={"pk": activity.pk}),
        {
            "title": "Boulings",
            "description": "",
            "duration_min": "60",
            "min_participants": "2",
            "deadline": "",
            "window_start": "",
            "window_end": "",
            "max_wait_days": "5",
        },
    )
    assert response.status_code == 302
    activity.refresh_from_db()
    assert activity.max_wait_days == 5


def test_alternative_slots_skip_the_current_time(setup, alice, bob):
    free_two = create_activity(setup, alice, "Boulings", "", 60, 2, now=NOW)
    respond(free_two, bob, True)
    recalculate_group(setup, now=NOW)
    options = alternative_slots(free_two, now=NOW)
    assert [o["start"] for o in options] == [dt(12, 10), dt(9, 12), dt(12, 12)]
    assert all(len(o["attendees"]) >= 2 for o in options)


def test_alternative_slots_list_who_cannot_attend(setup, alice, bob, carol):
    activity, _ = plan(setup, alice, bob, carol, max_wait_days=0)
    options = alternative_slots(activity, now=NOW)
    on_the_twelfth = [o for o in options if o["start"].day == 12]
    assert on_the_twelfth and on_the_twelfth[0]["missing"] == []
    assert any(carol in o["missing"] for o in options if o["start"].day == 10)


def test_alternative_slots_exclude_time_taken_by_other_activities(setup, alice, bob):
    first = create_activity(setup, alice, "Pirmā", "", 240, 2, now=NOW)
    respond(first, bob, True)
    second = create_activity(setup, alice, "Otrā", "", 60, 2, now=NOW)
    respond(second, bob, True)
    recalculate_group(setup, now=NOW)
    options = alternative_slots(second, now=NOW)
    # The first activity uses the whole of the 10th (or whole of the 12th).
    taken_day = ScheduledEvent.objects.get(activity=first).start_at.day
    assert all(o["start"].day != taken_day for o in options)


def test_options_page_requires_login(client, setup, alice):
    activity = create_activity(setup, alice, "Boulings", "", 60, 2, now=NOW)
    response = client.get(reverse("scheduler:options", kwargs={"pk": activity.pk}))
    assert response.status_code == 302


def test_options_page_is_hidden_from_non_members(client, setup, alice):
    from django.contrib.auth import get_user_model

    activity = create_activity(setup, alice, "Boulings", "", 60, 2, now=NOW)
    outsider = get_user_model().objects.create_user("dave", password="test12345")
    client.force_login(outsider)
    response = client.get(reverse("scheduler:options", kwargs={"pk": activity.pk}))
    assert response.status_code == 404


def test_options_page_shows_the_alternatives(client, setup, alice, bob):
    activity = create_activity(setup, alice, "Boulings", "", 60, 2, now=NOW)
    respond(activity, bob, True)
    client.force_login(alice)
    response = client.get(reverse("scheduler:options", kwargs={"pk": activity.pk}))
    assert response.status_code == 200
    assert "options" in response.context