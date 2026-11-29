from django.db import transaction

from .models import Group, Membership


class InvalidInviteCode(Exception):
    """Norādītais uzaicinājuma kods neeksistē."""


class AlreadyMember(Exception):
    """Lietotājs jau ir šīs grupas dalībnieks."""


@transaction.atomic
def create_group(name: str, user) -> Group:
    """Izveido grupu un padara izveidotāju par tās administratoru (FR-04, FR-05)."""
    group = Group.objects.create(name=name.strip(), created_by=user)
    Membership.objects.create(group=group, user=user, role=Membership.Role.ADMIN)
    return group


def join_group(user, invite_code: str) -> Membership:
    """Pievieno lietotāju grupai pēc uzaicinājuma koda (FR-06)."""
    try:
        group = Group.objects.get(invite_code=invite_code.strip().upper())
    except Group.DoesNotExist:
        raise InvalidInviteCode(invite_code)

    membership, created = Membership.objects.get_or_create(group=group, user=user)
    if not created:
        raise AlreadyMember(f"{user} jau ir grupā {group}")
    return membership