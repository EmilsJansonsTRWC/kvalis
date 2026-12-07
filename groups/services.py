from django.db import transaction

from .models import Group, Membership


class InvalidInviteCode(Exception):
    """Norādītais uzaicinājuma kods neeksistē."""


class AlreadyMember(Exception):
    """Lietotājs jau ir šīs grupas dalībnieks."""


class NotInGroup(Exception):
    """Lietotājs nav šīs grupas dalībnieks."""


class NotAdmin(Exception):
    """Darbību drīkst veikt tikai grupas administrators."""


class CannotRemoveSelf(Exception):
    """Administrators sevi nevar noņemt; jāizmanto iziešana no grupas."""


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


@transaction.atomic
def leave_group(user, group) -> bool:
    """Lietotājs atstāj grupu (FR-07).

    Ja aizejošais ir vienīgais administrators, par administratoru kļūst
    visilgāk grupā esošais dalībnieks. Ja aiziet pēdējais dalībnieks,
    grupa tiek dzēsta. Atgriež True, ja grupa tika dzēsta.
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

    membership.delete()
    return False


def remove_member(group, admin, target) -> None:
    """Administrators noņem dalībnieku no grupas (FR-08)."""
    if not Membership.objects.filter(
        group=group, user=admin, role=Membership.Role.ADMIN
    ).exists():
        raise NotAdmin("Dalībniekus drīkst noņemt tikai administrators.")
    if admin.pk == target.pk:
        raise CannotRemoveSelf("Sevi nevar noņemt; izmanto iziešanu no grupas.")
    deleted, _ = Membership.objects.filter(group=group, user=target).delete()
    if not deleted:
        raise NotInGroup(f"{target} nav grupā {group}")