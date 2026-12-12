from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone as dj_timezone

from availability.grid import monday_of
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.services import group_free_time

RIGA = ZoneInfo("Europe/Riga")
NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


def test_group_free_time_includes_every_member(group, alice, bob, carol):
    AvailabilitySlot.objects.create(
        user=alice,
        start_at=datetime(2030, 1, 10, 9, tzinfo=timezone.utc),
        end_at=datetime(2030, 1, 10, 13, tzinfo=timezone.utc),
    )
    result = group_free_time(group, now=NOW)
    assert set(result) == {alice.pk, bob.pk, carol.pk}
    assert result[alice.pk] == [
        (
            datetime(2030, 1, 10, 9, tzinfo=timezone.utc),
            datetime(2030, 1, 10, 13, tzinfo=timezone.utc),
        )
    ]
    assert result[bob.pk] == []


def test_heatmap_requires_login(client, group):
    response = client.get(reverse("scheduler:heatmap", kwargs={"group_pk": group.pk}))
    assert response.status_code == 302


def test_heatmap_denied_for_non_member(client, group):
    from django.contrib.auth import get_user_model

    outsider = get_user_model().objects.create_user("dave", password="test12345")
    client.force_login(outsider)
    response = client.get(reverse("scheduler:heatmap", kwargs={"group_pk": group.pk}))
    assert response.status_code == 404


def test_heatmap_counts_members_free_at_the_same_time(client, group, alice, bob):
    monday = monday_of(dj_timezone.localdate()) + timedelta(days=7)
    start = datetime.combine(monday, time(18), tzinfo=RIGA)
    for user in (alice, bob):
        AvailabilitySlot.objects.create(
            user=user, start_at=start, end_at=start + timedelta(hours=2)
        )
    client.force_login(alice)
    response = client.get(
        reverse("scheduler:heatmap", kwargs={"group_pk": group.pk}),
        {"week": monday.isoformat()},
    )
    assert response.status_code == 200
    assert response.context["members"] == 3
    assert response.context["best"] == 2
    assert response.context["rows"][12]["cells"][0]["value"] == 2  # 18:00 pirmdienā