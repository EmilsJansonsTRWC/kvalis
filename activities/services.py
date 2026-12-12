from django.db import transaction
from django.utils import timezone

from groups.models import Membership

from .models import Activity, ActivityResponse

MIN_DURATION = 15          # minūtes
MAX_DURATION = 24 * 60     # minūtes
MIN_PARTICIPANTS = 2


class NotAMember(Exception):
    """Lietotājs nav šīs grupas dalībnieks."""


class NotAllowed(Exception):
    """Lietotājam nav tiesību veikt šo darbību."""


class InvalidActivity(Exception):
    """Aktivitātes dati nav derīgi."""


def _require_member(group, user) -> None:
    if not Membership.objects.filter(group=group, user=user).exists():
        raise NotAMember(f"{user} nav grupas {group} dalībnieks")


@transaction.atomic
def create_activity(
    group,
    user,
    title,
    description,
    duration_min,
    min_participants,
    deadline=None,
    now=None,
):
    """Izveido aktivitāti; ierosinātājs automātiski ir ieinteresēts (FR-16, FR-18).

    deadline: nav obligāts vēlākais laiks, kad aktivitātei jānotiek.
    """
    _require_member(group, user)
    title = title.strip()
    if not title:
        raise InvalidActivity("Nosaukums nedrīkst būt tukšs.")
    if not MIN_DURATION <= duration_min <= MAX_DURATION:
        raise InvalidActivity("Ilgumam jābūt no 15 minūtēm līdz 24 stundām.")
    if min_participants < MIN_PARTICIPANTS:
        raise InvalidActivity("Minimālajam dalībnieku skaitam jābūt vismaz 2.")
    if deadline is not None and deadline <= (now or timezone.now()):
        raise InvalidActivity("Termiņam jābūt nākotnē.")

    activity = Activity.objects.create(
        group=group,
        title=title,
        description=description.strip(),
        duration_min=duration_min,
        min_participants=min_participants,
        deadline=deadline,
        created_by=user,
    )
    ActivityResponse.objects.create(activity=activity, user=user, interested=True)
    return activity


def respond(activity, user, interested: bool) -> ActivityResponse:
    """Saglabā vai maina dalībnieka atbildi (FR-17, FR-19)."""
    _require_member(activity.group, user)
    response, _ = ActivityResponse.objects.update_or_create(
        activity=activity, user=user, defaults={"interested": interested}
    )
    return response


def delete_activity(activity, user) -> None:
    """Dzēš aktivitāti: drīkst ierosinātājs vai grupas administrators (FR-20)."""
    is_admin = Membership.objects.filter(
        group=activity.group, user=user, role=Membership.Role.ADMIN
    ).exists()
    if user.pk != activity.created_by_id and not is_admin:
        raise NotAllowed("Aktivitāti drīkst dzēst tikai ierosinātājs vai administrators.")
    activity.delete()


def activity_overview(group, user) -> list[dict]:
    """Sagatavo grupas aktivitāšu sarakstu attēlošanai lietotājam."""
    is_admin = Membership.objects.filter(
        group=group, user=user, role=Membership.Role.ADMIN
    ).exists()
    result = []
    for activity in group.activities.prefetch_related("responses").order_by("-created_at"):
        responses = list(activity.responses.all())
        mine = next((r.interested for r in responses if r.user_id == user.pk), None)
        result.append(
            {
                "activity": activity,
                "interested_count": sum(1 for r in responses if r.interested),
                "my_response": mine,  # True, False vai None (vēl neatbildēja)
                "can_delete": is_admin or activity.created_by_id == user.pk,
            }
        )
    return result