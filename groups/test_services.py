import pytest
from django.contrib.auth import get_user_model

from groups.models import Membership
from groups.services import (
    AlreadyMember,
    InvalidInviteCode,
    create_group,
    join_group,
)

User = get_user_model()


@pytest.fixture
def alice(db):
    return User.objects.create_user("alice", password="test12345")


@pytest.fixture
def bob(db):
    return User.objects.create_user("bob", password="test12345")


def test_create_group_makes_creator_admin(alice):
    group = create_group("Draugi", alice)
    membership = Membership.objects.get(group=group, user=alice)
    assert membership.role == Membership.Role.ADMIN
    assert len(group.invite_code) == 8


def test_join_group_with_valid_code(alice, bob):
    group = create_group("Draugi", alice)
    membership = join_group(bob, group.invite_code)
    assert membership.role == Membership.Role.MEMBER
    assert group.memberships.count() == 2


def test_join_group_ignores_case_and_spaces(alice, bob):
    group = create_group("Draugi", alice)
    join_group(bob, f"  {group.invite_code.lower()} ")
    assert group.memberships.filter(user=bob).exists()


def test_join_group_with_invalid_code_raises(bob):
    with pytest.raises(InvalidInviteCode):
        join_group(bob, "NEEKSISTE")


def test_join_group_twice_raises(alice, bob):
    group = create_group("Draugi", alice)
    join_group(bob, group.invite_code)
    with pytest.raises(AlreadyMember):
        join_group(bob, group.invite_code)