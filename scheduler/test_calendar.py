from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from activities.models import Activity
from activities.services import create_activity
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.calendar_grid import PlannedEvent, build_calendar_week
from scheduler.models import ScheduledEvent, ScheduledParticipant

UTC = timezone.utc
RIGA = ZoneInfo("Europe/Riga")
MONDAY = date(2030, 1, 7)
WEEK = "2035-01-08"


def utc(day, hour, minute=0):
    return datetime(2030, 1, day, hour, minute, tzinfo=UTC)


def test_calendar_cell_states_and_event_title_once():
    free = [(utc(7, 16), utc(7, 20))]  # 18:00-22:00 in Riga
    event = PlannedEvent(1, "Boulings", "Draugi", "confirmed", utc(7, 17), utc(7, 18, 30))
    rows = build_calendar_week(free, [event], MONDAY, RIGA)
    states = [rows[r]["cells"][0]["state"] for r in range(36, 44)]
    assert states == ["free", "free", "event", "event", "event", "free", "free", "free"]
    assert rows[38]["cells"][0]["first"] is True
    assert rows[39]["cells"][0]["first"] is False
    assert rows[36]["cells"][1]["state"] == "busy"


def test_calendar_without_data_is_all_busy():
    rows = build_calendar_week([], [], MONDAY, RIGA)
    assert {c["state"] for r in rows for c in r["cells"]} == {"busy"}


@pytest.fixture
def planned(alice, bob):
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    activity = create_activity(group, alice, "Boulings", "", 120, 2)
    start = datetime(2035, 1, 8, 16, tzinfo=UTC)  # 18:00 in Riga
    event = ScheduledEvent.objects.create(
        activity=activity, start_at=start, end_at=start + timedelta(hours=2)
    )
    ScheduledParticipant.objects.create(event=event, user=alice)
    activity.status = Activity.Status.SCHEDULED
    activity.save()
    return activity


def cell_states(response, day=0):
    return [row["cells"][day]["state"] for row in response.context["rows"]]


def test_calendar_requires_login(client):
    assert client.get(reverse("scheduler:calendar")).status_code == 302


def test_calendar_shows_the_users_events(client, planned, alice):
    client.force_login(alice)
    response = client.get(reverse("scheduler:calendar"), {"week": WEEK})
    assert response.status_code == 200
    assert cell_states(response)[36:40] == ["event"] * 4
    assert [e.title for e in response.context["events"]] == ["Boulings"]


def test_calendar_does_not_show_other_users_events(client, planned, bob):
    client.force_login(bob)
    response = client.get(reverse("scheduler:calendar"), {"week": WEEK})
    assert "event" not in cell_states(response)
    assert response.context["events"] == []


def test_calendar_shows_free_time(client, alice):
    AvailabilitySlot.objects.create(
        user=alice,
        start_at=datetime(2035, 1, 8, 10, tzinfo=UTC),  # 12:00-14:00 in Riga
        end_at=datetime(2035, 1, 8, 12, tzinfo=UTC),
    )
    client.force_login(alice)
    response = client.get(reverse("scheduler:calendar"), {"week": WEEK})
    assert cell_states(response)[24:28] == ["free"] * 4
    assert cell_states(response)[28] == "busy"


def test_calendar_shows_events_from_all_groups(client, planned, alice, bob):
    other = create_group("Otra", alice)
    activity = create_activity(other, alice, "Kafija", "", 60, 2)
    start = datetime(2035, 1, 9, 8, tzinfo=UTC)
    event = ScheduledEvent.objects.create(
        activity=activity, start_at=start, end_at=start + timedelta(hours=1)
    )
    ScheduledParticipant.objects.create(event=event, user=alice)
    client.force_login(alice)
    response = client.get(reverse("scheduler:calendar"), {"week": WEEK})
    assert sorted(e.title for e in response.context["events"]) == ["Boulings", "Kafija"]