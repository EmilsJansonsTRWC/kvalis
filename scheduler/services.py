from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from activities.models import Activity
from activities.services import respond
from availability.intervals import (
    intersect_intervals,
    merge_intervals,
    subtract_interval,
)
from availability.models import AvailabilitySlot, RecurringAvailability
from availability.recurrence import expand_weekly
from groups.models import Membership

from .core import ActivityRequest, schedule
from .diagnostics import diagnose
from .models import ScheduledEvent, ScheduledParticipant

HORIZON_DAYS = 90  # plānošanas horizonts (2.2. sadaļa)


class NotParticipant(Exception):
    """Lietotājs nav šīs aktivitātes dalībnieks."""


class NotPending(Exception):
    """Aktivitāte vairs nav apstiprināšanas stadijā."""


def _build_availability(group, now):
    """Sagatavo grupas dalībnieku brīvo laiku plānošanas horizontā.

    Apvieno vienreizējos intervālus un atkārtotos nedēļas noteikumus, apgriež
    līdz horizontam un noņem laiku, ko jau aizņem apstiprinātas aktivitātes
    (jebkurā grupā, FR-23). Atgriež (horizonts, dalībnieku id, pieejamība).
    """
    window = (now, now + timedelta(days=HORIZON_DAYS))
    member_ids = set(
        Membership.objects.filter(group=group).values_list("user_id", flat=True)
    )

    raw = {user_id: [] for user_id in member_ids}
    for slot in AvailabilitySlot.objects.filter(user_id__in=member_ids, end_at__gt=now):
        raw[slot.user_id].append((slot.start_at, slot.end_at))

    # Atkārtotie noteikumi (piem., "katru otrdienu 18-22") pārvēršas intervālos
    rules = {user_id: [] for user_id in member_ids}
    for rule in RecurringAvailability.objects.filter(user_id__in=member_ids):
        rules[rule.user_id].append((rule.weekday, rule.start_time, rule.end_time))
    tz = timezone.get_current_timezone()
    for user_id, user_rules in rules.items():
        raw[user_id].extend(expand_weekly(user_rules, window, tz))

    availability = {
        user_id: intersect_intervals(merge_intervals(slots), [window])
        for user_id, slots in raw.items()
    }

    busy = ScheduledParticipant.objects.filter(
        user_id__in=member_ids,
        event__activity__status=Activity.Status.CONFIRMED,
        event__end_at__gt=now,
    ).select_related("event")
    for participant in busy:
        event = participant.event
        availability[participant.user_id] = subtract_interval(
            availability[participant.user_id], (event.start_at, event.end_at)
        )
    return window, member_ids, availability


def _request_for(activity, member_ids) -> ActivityRequest:
    """Pārvērš aktivitāti plānotāja pieprasījumā (ieinteresētie, kas vēl ir grupā)."""
    participants = frozenset(
        r.user_id
        for r in activity.responses.all()
        if r.interested and r.user_id in member_ids
    )
    return ActivityRequest(
        id=activity.pk,
        duration=timedelta(minutes=activity.duration_min),
        participants=participants,
        min_participants=activity.min_participants,
    )


def _store_assignment(activity, assignment) -> None:
    """Saglabā piešķirto laiku; nemainīta laika gadījumā saglabā apstiprinājumus."""
    event = ScheduledEvent.objects.filter(activity=activity).first()
    if event and (event.start_at, event.end_at) != (assignment.start, assignment.end):
        event.delete()  # laiks mainījies: apstiprinājumi jāsāk no jauna
        event = None
    if event is None:
        event = ScheduledEvent.objects.create(
            activity=activity, start_at=assignment.start, end_at=assignment.end
        )

    wanted = set(assignment.participants)
    event.participants.exclude(user_id__in=wanted).delete()
    existing = set(event.participants.values_list("user_id", flat=True))
    ScheduledParticipant.objects.bulk_create(
        [ScheduledParticipant(event=event, user_id=u) for u in wanted - existing]
    )


@transaction.atomic
def recalculate_group(group, now=None):
    """Pārrēķina grupas visu neapstiprināto aktivitāšu laikus (FR-27).

    Apstiprinātās aktivitātes netiek mainītas, un to laiks tiek noņemts
    dalībnieku brīvajam laikam visās viņu grupās (FR-23).
    """
    now = now or timezone.now()
    window, member_ids, availability = _build_availability(group, now)

    activities = list(
        group.activities.exclude(status=Activity.Status.CONFIRMED).prefetch_related(
            "responses"
        )
    )
    requests = {a.pk: _request_for(a, member_ids) for a in activities}

    result = schedule(list(requests.values()), availability, window)

    # Saglabā rezultātu un atjauno statusus (FR-21)
    for activity in activities:
        assignment = result.get(activity.pk)
        if assignment:
            _store_assignment(activity, assignment)
            activity.status = Activity.Status.SCHEDULED
        else:
            ScheduledEvent.objects.filter(activity=activity).delete()
            enough_interest = (
                len(requests[activity.pk].participants) >= activity.min_participants
            )
            activity.status = (
                Activity.Status.UNSCHEDULABLE
                if enough_interest
                else Activity.Status.PROPOSED
            )
        activity.save(update_fields=["status"])
    return result


def recalculate_for_user(user, now=None) -> None:
    """Pārrēķina visas lietotāja grupas (pieejamība attiecas uz visām grupām, FR-15)."""
    for group in user.member_groups.all():
        recalculate_group(group, now=now)


def explain_activity(activity, now=None):
    """Izskaidro, kāpēc aktivitāti nevar saplānot.

    Atgriež Diagnosis vai None, ja aktivitātei nav statusa "nav iespējams saplānot".
    Pieejamībai tiek noņemti arī grupā jau saplānotie laiki, lai skaidrojums
    atbilstu tam, ko plānotājs redzēja.
    """
    if activity.status != Activity.Status.UNSCHEDULABLE:
        return None
    now = now or timezone.now()
    group = activity.group
    _, member_ids, availability = _build_availability(group, now)

    planned = ScheduledParticipant.objects.filter(
        event__activity__group=group, event__end_at__gt=now
    ).select_related("event")
    for participant in planned:
        if participant.user_id in availability:
            availability[participant.user_id] = subtract_interval(
                availability[participant.user_id],
                (participant.event.start_at, participant.event.end_at),
            )

    return diagnose(_request_for(activity, member_ids), availability)


def _participant(event, user) -> ScheduledParticipant:
    if event.activity.status != Activity.Status.SCHEDULED:
        raise NotPending("Aktivitāte nav gaida apstiprinājumu.")
    try:
        return event.participants.get(user=user)
    except ScheduledParticipant.DoesNotExist:
        raise NotParticipant(f"{user} nepiedalās šajā aktivitātē")


@transaction.atomic
def confirm_event(event, user) -> ScheduledParticipant:
    """Dalībnieks apstiprina laiku; kad apstiprina visi, aktivitāte ir apstiprināta (FR-31)."""
    participant = _participant(event, user)
    participant.confirmed = True
    participant.save(update_fields=["confirmed"])
    if not event.participants.exclude(confirmed=True).exists():
        activity = event.activity
        activity.status = Activity.Status.CONFIRMED
        activity.save(update_fields=["status"])
    return participant


@transaction.atomic
def decline_event(event, user, now=None) -> None:
    """Noraidījums = "neinteresē"; plānošana tiek pārrēķināta (FR-31)."""
    _participant(event, user)
    activity = event.activity
    respond(activity, user, False)
    recalculate_group(activity.group, now=now)


def schedule_overview(group, user, now=None) -> list[dict]:
    """Grupas saplānotie laiki hronoloģiskā secībā (FR-28)."""
    now = now or timezone.now()
    events = (
        ScheduledEvent.objects.filter(activity__group=group, end_at__gt=now)
        .select_related("activity")
        .prefetch_related("participants__user")
        .order_by("start_at")
    )
    items = []
    for event in events:
        participants = list(event.participants.all())
        mine = next((p for p in participants if p.user_id == user.pk), None)
        items.append(
            {
                "event": event,
                "participants": participants,
                "confirmed_count": sum(1 for p in participants if p.confirmed),
                "can_answer": (
                    mine is not None
                    and mine.confirmed is None
                    and event.activity.status == Activity.Status.SCHEDULED
                ),
            }
        )
    return items