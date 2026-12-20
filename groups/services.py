"""Business logic for groups: creation, joining, leaving and removing members."""
from django.db import transaction

from activities.models import Activity, ActivityResponse

from .models import Group, Membership


class InvalidInviteCode(Exception):
    """The invite code does not exist."""


class AlreadyMember(Exception):
    """The user is already a member of the group."""


class NotInGroup(Exception):
    """The user is not a member of the group."""


class NotAdmin(Exception):
    """Only a group administrator may perform this action."""


class CannotRemoveSelf(Exception):
    """An administrator cannot remove himself; he has to leave the group."""


def _drop_user_content(group, user) -> None:
    """Remove a departing user's activities and answers in the group.

    An activity cannot exist without its organizer, so the activities he
    proposed are deleted; his answers to other activities are removed too.
    """
    Activity.objects.filter(group=group, created_by=user).delete()
    ActivityResponse.objects.filter(activity__group=group, user=user).delete()


@transaction.atomic
def create_group(name: str, user) -> Group:
    """Create a group and make its creator the administrator (FR-04, FR-05)."""
    group = Group.objects.create(name=name.strip(), created_by=user)
    Membership.objects.create(group=group, user=user, role=Membership.Role.ADMIN)
    return group


def join_group(user, invite_code: str) -> Membership:
    """Add the user to a group by invite code (FR-06)."""
    try:
        group = Group.objects.get(invite_code=invite_code.strip().upper())
    except Group.DoesNotExist:
        raise InvalidInviteCode(invite_code)

    membership, created = Membership.objects.get_or_create(group=group, user=user)
    if not created:
        raise AlreadyMember(f"{user} jau ir grupā {group}")
    return membership


@transaction.atomic
def leave_group(user, group) -> bool:
    """A user leaves a group (FR-07).

    If the leaving user is the only administrator, the longest-standing member
    becomes administrator. If the last member leaves, the group is deleted.
    Returns True if the group was deleted.
    """
    membership = Membership.objects.filter(group=group, user=user).first()
    if membership is None:
        raise NotInGroup(f"{user} nav grupā {group}")

    others = group.memberships.exclude(pk=membership.pk)
    if not others.exists():
        group.delete()
        return True

    if membership.role == Membership.Role.ADMIN and not others.filter(
        role=Membership.Role.ADMIN
    ).exists():
        successor = others.order_by("joined_at", "pk").first()
        successor.role = Membership.Role.ADMIN
        successor.save(update_fields=["role"])

    _drop_user_content(group, user)
    membership.delete()
    return False


@transaction.atomic
def remove_member(group, admin, target) -> None:
    """An administrator removes a member from the group (FR-08)."""
    if not Membership.objects.filter(
        group=group, user=admin, role=Membership.Role.ADMIN
    ).exists():
        raise NotAdmin("Dalībniekus drīkst noņemt tikai administrators.")
    if admin.pk == target.pk:
        raise CannotRemoveSelf("Sevi nevar noņemt; izmanto iziešanu no grupas.")
    if not Membership.objects.filter(group=group, user=target).exists():
        raise NotInGroup(f"{target} nav grupā {group}")
    _drop_user_content(group, target)
    Membership.objects.filter(group=group, user=target).delete()