from datetime import datetime, timezone

import pytest
from django.urls import reverse

from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.export import events_for_user
from scheduler.models import ScheduledEvent
from scheduler.services import confirm_event, recalculate_group

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def free_time(alice, bob):
    for user in (alice, bob):
        AvailabilitySlot.objects.create(user=user, start_at=dt(9), end_at=dt(13))


def plan(name, creator, other, title):
    group = create_group(name, creator)
    join_group(other, group.invite_code)
    activity = create_activity(group, creator, title, "", 60, 2)
    respond(activity, other, True)
    recalculate_group(group, now=NOW)
    return group, activity


def test_events_for_user_returns_scheduled_event(alice, bob):
    plan("Draugi", alice, bob, "Boulings")
    events = events_for_user(alice, now=NOW)
    assert len(events) == 1
    assert events[0].summary == "Boulings"
    assert events[0].start == dt(9)
    assert events[0].tentative is True
    assert "Grupa: Draugi" in events[0].description


def test_confirmed_event_is_not_tentative(alice, bob):
    _, activity = plan("Draugi", alice, bob, "Boulings")
    event = ScheduledEvent.objects.get(activity=activity)
    confirm_event(event, alice)
    confirm_event(event, bob)
    assert events_for_user(alice, now=NOW)[0].tentative is False


def test_group_filter(alice, bob):
    group1, _ = plan("A", alice, bob, "Boulings")
    plan("B", alice, bob, "Kafija")
    titles = [e.summary for e in events_for_user(alice, group=group1, now=NOW)]
    assert titles == ["Boulings"]


def test_past_events_are_excluded(alice, bob):
    plan("Draugi", alice, bob, "Boulings")
    later = datetime(2030, 2, 1, tzinfo=timezone.utc)
    assert events_for_user(alice, now=later) == []


def test_non_participant_has_no_events(alice, bob, carol):
    plan("Draugi", alice, bob, "Boulings")
    assert events_for_user(carol, now=NOW) == []


def test_export_requires_login(client):
    assert client.get(reverse("scheduler:export")).status_code == 302


def test_export_returns_calendar_file(client, alice, bob):
    plan("Draugi", alice, bob, "Boulings")
    client.force_login(alice)
    response = client.get(reverse("scheduler:export"))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/calendar")
    assert "attachment" in response["Content-Disposition"]
    body = response.content.decode()
    assert "BEGIN:VEVENT" in body
    assert "Boulings" in body


def test_group_export_denied_for_non_member(client, alice, bob, carol):
    group, _ = plan("Draugi", alice, bob, "Boulings")
    client.force_login(carol)
    response = client.get(reverse("scheduler:export_group", kwargs={"group_pk": group.pk}))
    assert response.status_code == 404


def test_group_export_contains_only_that_group(client, alice, bob):
    group1, _ = plan("A", alice, bob, "Boulings")
    plan("B", alice, bob, "Kafija")
    client.force_login(alice)
    body = client.get(
        reverse("scheduler:export_group", kwargs={"group_pk": group1.pk})
    ).content.decode()
    assert "Boulings" in body
    assert "Kafija" not in body