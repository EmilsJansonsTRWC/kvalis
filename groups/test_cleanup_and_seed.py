import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from activities.models import Activity, ActivityResponse
from activities.services import create_activity, respond
from groups.models import Group
from groups.services import create_group, join_group, leave_group, remove_member


@pytest.fixture
def group(alice, bob):
    g = create_group("Draugi", alice)
    join_group(bob, g.invite_code)
    return g


def test_leaving_removes_own_activities_and_answers(group, alice, bob):
    mine = create_activity(group, bob, "Mana", "", 60, 2)
    other = create_activity(group, alice, "Cita", "", 60, 2)
    respond(other, bob, True)
    leave_group(bob, group)
    assert not Activity.objects.filter(pk=mine.pk).exists()
    assert Activity.objects.filter(pk=other.pk).exists()
    assert not ActivityResponse.objects.filter(activity=other, user=bob).exists()


def test_removing_a_member_removes_his_activities(group, alice, bob):
    mine = create_activity(group, bob, "Mana", "", 60, 2)
    remove_member(group, alice, bob)
    assert not Activity.objects.filter(pk=mine.pk).exists()


@pytest.mark.django_db
def test_seed_demo_is_idempotent():
    call_command("seed_demo")
    call_command("seed_demo")
    assert get_user_model().objects.filter(username__startswith="demo").count() == 5
    assert Group.objects.filter(name="Demo group").count() == 1
    assert Activity.objects.filter(group__name="Demo group").count() == 2