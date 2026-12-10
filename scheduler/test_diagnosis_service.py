from datetime import datetime, timezone

import pytest

from activities.services import create_activity, respond
from availability.models import AvailabilitySlot
from groups.services import create_group, join_group
from scheduler.services import explain_activity, recalculate_group

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def dt(hour, day=10):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def free(user, start, end):
    AvailabilitySlot.objects.create(user=user, start_at=dt(start), end_at=dt(end))


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


def test_explain_names_the_absent_user(group, alice, bob, carol):
    free(alice, 9, 13)
    free(bob, 9, 13)
    free(carol, 15, 16)
    activity = create_activity(group, alice, "Boulings", "", 60, 3)
    respond(activity, bob, True)
    respond(activity, carol, True)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()

    diagnosis = explain_activity(activity, now=NOW)

    assert diagnosis.needed == 3
    assert diagnosis.best_attendance == 2
    assert diagnosis.absent == frozenset({carol.pk})


def test_explain_reports_user_without_availability(group, alice, bob):
    free(alice, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, 2)
    respond(activity, bob, True)
    recalculate_group(group, now=NOW)
    activity.refresh_from_db()

    diagnosis = explain_activity(activity, now=NOW)

    assert diagnosis.no_availability == frozenset({bob.pk})


def test_explain_returns_none_for_activity_that_is_not_unschedulable(group, alice):
    free(alice, 9, 13)
    activity = create_activity(group, alice, "Boulings", "", 60, 2)
    recalculate_group(group, now=NOW)  # ieinteresēts tikai viens: paliek "ierosināta"
    activity.refresh_from_db()

    assert explain_activity(activity, now=NOW) is None