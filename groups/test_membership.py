import pytest

from groups.models import Group, Membership
from groups.services import (
    CannotRemoveSelf,
    NotAdmin,
    NotInGroup,
    create_group,
    join_group,
    leave_group,
    remove_member,
)


@pytest.fixture
def group(alice, bob, carol):
    g = create_group("Draugi", alice)  # alice ir administratore
    join_group(bob, g.invite_code)
    join_group(carol, g.invite_code)
    return g


def test_member_can_leave(group, bob):
    assert leave_group(bob, group) is False
    assert not Membership.objects.filter(group=group, user=bob).exists()


def test_only_admin_leaving_promotes_longest_member(group, alice, bob):
    leave_group(alice, group)
    assert Membership.objects.get(group=group, user=bob).role == Membership.Role.ADMIN


def test_admin_leaving_with_another_admin_promotes_nobody(group, alice, bob, carol):
    Membership.objects.filter(group=group, user=bob).update(role=Membership.Role.ADMIN)
    leave_group(alice, group)
    assert Membership.objects.get(group=group, user=carol).role == Membership.Role.MEMBER


def test_last_member_leaving_deletes_group(alice):
    group = create_group("Viens", alice)
    assert leave_group(alice, group) is True
    assert not Group.objects.filter(pk=group.pk).exists()


def test_leaving_without_membership_raises(group, alice):
    outsider = type(alice).objects.create_user("outsider", password="test12345")
    with pytest.raises(NotInGroup):
        leave_group(outsider, group)


def test_admin_can_remove_member(group, alice, bob):
    remove_member(group, alice, bob)
    assert not Membership.objects.filter(group=group, user=bob).exists()


def test_non_admin_cannot_remove_member(group, bob, carol):
    with pytest.raises(NotAdmin):
        remove_member(group, bob, carol)
    assert Membership.objects.filter(group=group, user=carol).exists()


def test_admin_cannot_remove_self(group, alice):
    with pytest.raises(CannotRemoveSelf):
        remove_member(group, alice, alice)


def test_removing_non_member_raises(group, alice, bob):
    leave_group(bob, group)
    with pytest.raises(NotInGroup):
        remove_member(group, alice, bob)