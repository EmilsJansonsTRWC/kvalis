"""Business logic for activities: creation, editing, responses and deletion."""
from datetime import time

from django.db import transaction
from django.utils import timezone

from availability.timegrid import SLOT_MINUTES, floor_to_slot
from groups.models import Membership
from notifications.services import notify

from .models import Activity, ActivityResponse

MIN_DURATION = 30  # minutes
MAX_DURATION = 24 * 60  # minutes
DURATION_STEP = 30  # durations are chosen in half-hour steps
MIN_PARTICIPANTS = 2
MAX_WAIT_DAYS = 60  # longest allowed waiting time for more attendees


class NotAMember(Exception):
    """The user is not a member of the group."""


class NotAllowed(Exception):
    """The user may not perform this action."""


class InvalidActivity(Exception):
    """The activity data is not valid."""


def _require_member(group, user) -> None:
    if not Membership.objects.filter(group=group, user=user).exists():
        raise NotAMember(f"{user} nav grupas {group} dalībnieks")


def _can_manage(activity, user) -> bool:
    """The organizer or a group administrator may edit and delete an activity."""
    if activity.created_by_id == user.pk:
        return True
    return Membership.objects.filter(
        group=activity.group, user=user, role=Membership.Role.ADMIN
    ).exists()


def _time_aligned(value: time) -> bool:
    return value.minute % SLOT_MINUTES == 0 and value.second == 0


def _window_minutes(window_start: time, window_end: time) -> int:
    """Length of a daily window in minutes (the window may cross midnight)."""
    start = window_start.hour * 60 + window_start.minute
    end = window_end.hour * 60 + window_end.minute
    return (end - start) % (24 * 60)


def _validate(
    title, duration_min, min_participants, window_start, window_end, max_wait_days=None
) -> str:
    """Validate activity fields and return the cleaned title."""
    title = title.strip()
    if not title:
        raise InvalidActivity("Nosaukums nedrīkst būt tukšs.")
    if not MIN_DURATION <= duration_min <= MAX_DURATION or duration_min % DURATION_STEP:
        raise InvalidActivity(
            "Ilgumam jābūt no 30 minūtēm līdz 24 stundām ar soli 30 minūtes."
        )
    if min_participants is not None and min_participants < MIN_PARTICIPANTS:
        raise InvalidActivity("Minimālajam dalībnieku skaitam jābūt vismaz 2.")
    if max_wait_days is not None and not 0 <= max_wait_days <= MAX_WAIT_DAYS:
        raise InvalidActivity(f"Gaidīšanas laikam jābūt no 0 līdz {MAX_WAIT_DAYS} dienām.")
    if (window_start is None) != (window_end is None):
        raise InvalidActivity("Norādi gan dienas laika sākumu, gan beigas.")
    if window_start is not None:
        if window_start == window_end:
            raise InvalidActivity("Dienas laika sākums un beigas nedrīkst būt vienādi.")
        if not (_time_aligned(window_start) and _time_aligned(window_end)):
            raise InvalidActivity("Dienas laikam jābūt ar pusstundas precizitāti.")
        if duration_min > _window_minutes(window_start, window_end):
            raise InvalidActivity("Aktivitāte neietilpst izvēlētajā dienas laikā.")
    return title


def _clean_deadline(deadline, now):
    """Round the deadline down to the half-hour grid and require the future."""
    if deadline is None:
        return None
    deadline = floor_to_slot(deadline)
    if deadline <= (now or timezone.now()):
        raise InvalidActivity("Termiņam jābūt nākotnē.")
    return deadline


@transaction.atomic
def create_activity(
    group,
    user,
    title,
    description,
    duration_min,
    min_participants=None,
    deadline=None,
    window_start=None,
    window_end=None,
    max_wait_days=None,
    now=None,
):
    """Create an activity; the organizer is automatically interested (FR-16, FR-18).

    min_participants: None means that every interested person must attend.
    deadline: optional latest moment by which the activity must end.
    window_start / window_end: optional daily time window (e.g. 14:00-17:00).
    max_wait_days: optional limit for waiting for more attendees.
    """
    _require_member(group, user)
    title = _validate(
        title, duration_min, min_participants, window_start, window_end, max_wait_days
    )
    deadline = _clean_deadline(deadline, now)

    activity = Activity.objects.create(
        group=group,
        title=title,
        description=description.strip(),
        duration_min=duration_min,
        min_participants=min_participants,
        deadline=deadline,
        window_start=window_start,
        window_end=window_end,
        max_wait_days=max_wait_days,
        created_by=user,
    )
    ActivityResponse.objects.create(activity=activity, user=user, interested=True)
    return activity


@transaction.atomic
def update_activity(
    activity,
    user,
    title,
    description,
    duration_min,
    min_participants=None,
    deadline=None,
    window_start=None,
    window_end=None,
    max_wait_days=None,
    now=None,
):
    """Edit an activity (organizer or group administrator only).

    If a parameter that affects scheduling changes, the current time is
    dropped, the status goes back to "proposed" and the participants are told
    that the activity will be rescheduled.
    """
    if not _can_manage(activity, user):
        raise NotAllowed("Aktivitāti drīkst rediģēt tikai ierosinātājs vai administrators.")
    title = _validate(
        title, duration_min, min_participants, window_start, window_end, max_wait_days
    )
    deadline = _clean_deadline(deadline, now)

    scheduling_changed = (
        activity.duration_min != duration_min
        or activity.min_participants != min_participants
        or activity.deadline != deadline
        or activity.window_start != window_start
        or activity.window_end != window_end
        or activity.max_wait_days != max_wait_days
    )
    activity.title = title
    activity.description = description.strip()
    activity.duration_min = duration_min
    activity.min_participants = min_participants
    activity.deadline = deadline
    activity.window_start = window_start
    activity.window_end = window_end
    activity.max_wait_days = max_wait_days

    if scheduling_changed:
        # Imported here to avoid a circular import at module load time.
        from scheduler.models import ScheduledEvent

        event = ScheduledEvent.objects.filter(activity=activity).first()
        if event is not None:
            notify(
                event.participants.values_list("user_id", flat=True),
                f"Aktivitātes “{title}” parametri mainīti, laiks tiks pārplānots.",
                activity.group,
            )
            event.delete()
        activity.status = Activity.Status.PROPOSED
    activity.save()
    return activity


def respond(activity, user, interested: bool) -> ActivityResponse:
    """Save or change a member's answer (FR-17, FR-19).

    The organizer cannot opt out of his own activity: he has to delete it.
    """
    _require_member(activity.group, user)
    if not interested and user.pk == activity.created_by_id:
        raise NotAllowed("Organizētājs nevar atteikties no savas aktivitātes.")
    response, _ = ActivityResponse.objects.update_or_create(
        activity=activity, user=user, defaults={"interested": interested}
    )
    return response


def delete_activity(activity, user) -> None:
    """Delete an activity: allowed for the organizer or a group admin (FR-20)."""
    if not _can_manage(activity, user):
        raise NotAllowed("Aktivitāti drīkst dzēst tikai ierosinātājs vai administrators.")
    activity.delete()


def activity_overview(group, user) -> list[dict]:
    """Prepare the group's activity list for display to one user."""
    result = []
    for activity in group.activities.prefetch_related("responses").order_by("-created_at"):
        responses = list(activity.responses.all())
        mine = next((r.interested for r in responses if r.user_id == user.pk), None)
        can_manage = _can_manage(activity, user)
        result.append(
            {
                "activity": activity,
                "interested_count": sum(1 for r in responses if r.interested),
                "my_response": mine,  # True, False or None (not answered yet)
                "can_delete": can_manage,
                "can_edit": can_manage,
                "is_organizer": activity.created_by_id == user.pk,
                "min_required": activity.min_participants,  # None = everybody
            }
        )
    return result