from datetime import datetime, time, timezone

from django.urls import reverse

from availability.models import AvailabilitySlot
from availability.services import add_rule
from availability.week import free_intervals

UTC = timezone.utc


def dt(day, hour):
    return datetime(2030, 1, day, hour, 0, tzinfo=UTC)


WINDOW = (dt(1, 0), dt(15, 0))


def test_free_intervals_combines_slots_and_weekly_rules(alice, bob):
    AvailabilitySlot.objects.create(user=alice, start_at=dt(3, 9), end_at=dt(3, 11))
    AvailabilitySlot.objects.create(user=bob, start_at=dt(4, 9), end_at=dt(4, 11))
    add_rule(alice, 1, time(18), time(22))  # otrdiena 18:00-22:00 Rīgā
    result = free_intervals(alice, WINDOW)
    in_utc = [(s.astimezone(UTC), e.astimezone(UTC)) for s, e in result]
    assert in_utc == [
        (dt(1, 16), dt(1, 20)),
        (dt(3, 9), dt(3, 11)),
        (dt(8, 16), dt(8, 20)),
    ]


def test_free_intervals_excludes_slots_outside_window(alice):
    AvailabilitySlot.objects.create(
        user=alice,
        start_at=datetime(2030, 2, 1, 9, tzinfo=UTC),
        end_at=datetime(2030, 2, 1, 11, tzinfo=UTC),
    )
    assert free_intervals(alice, WINDOW) == []


def test_week_page_requires_login(client):
    assert client.get(reverse("availability:week")).status_code == 302


def test_week_page_shows_free_hours(client, alice):
    AvailabilitySlot.objects.create(user=alice, start_at=dt(7, 16), end_at=dt(7, 18))
    client.force_login(alice)
    response = client.get(reverse("availability:week"), {"week": "2030-01-07"})
    assert response.status_code == 200
    rows = response.context["rows"]
    assert rows[12]["cells"][0]["percent"] == 100  # 18:00 pirmdienā
    assert rows[14]["cells"][0]["percent"] == 0  # 20:00 pirmdienā


def test_week_page_ignores_invalid_week_parameter(client, alice):
    client.force_login(alice)
    response = client.get(reverse("availability:week"), {"week": "abc"})
    assert response.status_code == 200