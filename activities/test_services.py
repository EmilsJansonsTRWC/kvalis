import pytest

from activities.models import Activity, ActivityResponse
from activities.services import (
    InvalidActivity,
    NotAllowed,
    NotAMember,
    activity_overview,
    create_activity,
    delete_activity,
    respond,
)
from groups.services import create_group, join_group


@pytest.fixture
def group(alice, bob):
    g = create_group("Draugi", alice)  # alice ir administratore
    join_group(bob, g.invite_code)
    return g


def make(group, user, **overrides):
    params = {
        "title": "Boulings",
        "description": "",
        "duration_min": 120,
        "min_participants": 2,
    }
    params.update(overrides)
    return create_activity(group, user, **params)


def test_creator_is_marked_interested(group, alice):
    activity = make(group, alice)
    assert activity.status == Activity.Status.PROPOSED
    assert ActivityResponse.objects.get(activity=activity, user=alice).interested


def test_non_member_cannot_create(group, carol):
    with pytest.raises(NotAMember):
        make(group, carol)


@pytest.mark.parametrize("duration", [0, 10, 1441])
def test_invalid_duration_raises(group, alice, duration):
    with pytest.raises(InvalidActivity):
        make(group, alice, duration_min=duration)


def test_too_few_participants_raises(group, alice):
    with pytest.raises(InvalidActivity):
        make(group, alice, min_participants=1)


def test_blank_title_raises(group, alice):
    with pytest.raises(InvalidActivity):
        make(group, alice, title="   ")


def test_changing_response_updates_not_duplicates(group, alice, bob):
    activity = make(group, alice)
    respond(activity, bob, True)
    respond(activity, bob, False)
    responses = ActivityResponse.objects.filter(activity=activity, user=bob)
    assert responses.count() == 1
    assert responses[0].interested is False


def test_non_member_cannot_respond(group, alice, carol):
    activity = make(group, alice)
    with pytest.raises(NotAMember):
        respond(activity, carol, True)


def test_creator_can_delete_own_activity(group, bob):
    activity = make(group, bob)
    delete_activity(activity, bob)
    assert Activity.objects.count() == 0


def test_admin_can_delete_others_activity(group, alice, bob):
    activity = make(group, bob)
    delete_activity(activity, alice)
    assert Activity.objects.count() == 0


def test_regular_member_cannot_delete_others_activity(group, alice, bob):
    activity = make(group, alice)
    with pytest.raises(NotAllowed):
        delete_activity(activity, bob)
    assert Activity.objects.count() == 1


def test_overview_counts_interest_and_own_response(group, alice, bob):
    activity = make(group, alice)
    respond(activity, bob, True)
    overview = activity_overview(group, bob)
    assert len(overview) == 1
    assert overview[0]["interested_count"] == 2
    assert overview[0]["my_response"] is True
    assert overview[0]["can_delete"] is False