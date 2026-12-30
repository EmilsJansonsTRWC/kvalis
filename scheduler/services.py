"""Scheduling services: recalculation, confirmation, diagnostics and overviews."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from activities.models import Activity, ActivityResponse
from activities.services import MIN_PARTICIPANTS, respond
from availability.intervals import (
    intersect_intervals,
    merge_intervals,
    subtract_interval,
)
from availability.models import AvailabilitySlot, RecurringAvailability
from availability.recurrence import expand_daily, expand_weekly
from availability.timegrid import ceil_to_slot
from groups.models import Group, Membership
from notifications.services import describe_time, notify

from .core import ActivityRequest, find_top_slots, schedule
from .diagnostics import diagnose
from .models import ScheduledEvent, ScheduledParticipant

HORIZON_DAYS = 90  # planning horizon (section 2.2.4)


class NotParticipant(Exception):
    """The user does not take part in this activity."""


class NotPending(Exception):
    """The activity is no longer waiting for confirmations."""


class OrganizerCannotDecline(Exception):
    """The organizer cannot decline his own activity; he has to delete it."""


def _build_availability(group, now):
    """Prepare the free time of all group members inside the planning horizon.

    Combines one-off intervals and weekly rules, clips them to the horizon and
    removes time that is already taken by confirmed activities (in any group,
    FR-23). The horizon starts at the next half-hour boundary.
    Returns (horizon, member ids, availability).
    """
    horizon_start = ceil_to_slot(now)
    window = (horizon_start, horizon_start + timedelta(days=HORIZON_DAYS))
    member_ids = set(
        Membership.objects.filter(group=group).values_list("user_id", flat=True)
    )

    raw = {user_id: [] for user_id in member_ids}
    for slot in AvailabilitySlot.objects.filter(user_id__in=member_ids, end_at__gt=now):
        raw[slot.user_id].append((slot.start_at, slot.end_at))

    # Weekly rules (e.g. "every Tuesday 18-22") become concrete intervals.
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


def _request_for(activity, member_ids, window) -> ActivityRequest:
    """Convert an activity into a scheduler request.

    Participants are the interested users who are still in the group. The
    organizer is always required. Without a minimum, everybody interested must
    be able to attend (but at least two people are needed).
    """
    participants = frozenset(
        r.user_id
        for r in activity.responses.all()
        if r.interested and r.user_id in member_ids
    )
    allowed = None
    if activity.window_start is not None and activity.window_end is not None:
        allowed = tuple(
            expand_daily(
                activity.window_start,
                activity.window_end,
                window,
                timezone.get_current_timezone(),
            )
        )
    minimum = activity.min_participants or max(MIN_PARTICIPANTS, len(participants))
    max_wait = (
        timedelta(days=activity.max_wait_days)
        if activity.max_wait_days is not None
        else None
    )
    return ActivityRequest(
        id=activity.pk,
        duration=timedelta(minutes=activity.duration_min),
        participants=participants,
        min_participants=minimum,
        deadline=activity.deadline,
        required=frozenset({activity.created_by_id}) & participants,
        allowed=allowed,
        max_wait=max_wait,
    )


def _store_assignment(activity, assignment):
    """Save the assigned time; keep confirmations if the time did not change.

    Returns (kind of change, added user ids, removed user ids), where the kind
    is "created", "changed" or "unchanged".
    """
    event = ScheduledEvent.objects.filter(activity=activity).first()
    had_event = event is not None
    if event and (event.start_at, event.end_at) != (assignment.start, assignment.end):
        event.delete()  # the time changed: confirmations start from scratch
        event = None

    change = "unchanged"
    if event is None:
        event = ScheduledEvent.objects.create(
            activity=activity, start_at=assignment.start, end_at=assignment.end
        )
        change = "changed" if had_event else "created"

    wanted = set(assignment.participants)
    existing = set(event.participants.values_list("user_id", flat=True))
    added = wanted - existing
    removed = existing - wanted
    event.participants.filter(user_id__in=removed).delete()
    ScheduledParticipant.objects.bulk_create(
        [ScheduledParticipant(event=event, user_id=u) for u in added]
    )
    return change, added, removed

def _join_confirmed(group, member_ids, availability, joined, now):
    """Let late-interested members join activities that are already confirmed.

    A confirmed activity keeps its time. A member who becomes interested later
    joins it if he is free for the whole time (and not busy with another
    confirmed activity, which is already removed from `availability`) and gets
    a notification. A member who cannot attend is told once, right after he
    showed interest (`joined`); if he becomes free later, he is added then.
    Returns the ids of the users added to events.
    """
    added = set()
    confirmed = group.activities.filter(
        status=Activity.Status.CONFIRMED, event__end_at__gt=now
    ).select_related("event").prefetch_related("responses")
    for activity in confirmed:
        event = activity.event
        participant_ids = set(event.participants.values_list("user_id", flat=True))
        interested = {
            r.user_id
            for r in activity.responses.all()
            if r.interested and r.user_id in member_ids
        }
        span = [(event.start_at, event.end_at)]
        when = describe_time(event.start_at, event.end_at)
        for user_id in sorted(interested - participant_ids):
            if intersect_intervals(availability.get(user_id, []), span) == span:
                # The time is already agreed, so the newcomer is confirmed at once.
                ScheduledParticipant.objects.create(
                    event=event, user_id=user_id, confirmed=True
                )
                notify(
                    [user_id],
                    f"Tu vari piedalīties aktivitātē “{activity.title}”: {when}.",
                    group,
                )
                added.add(user_id)
            elif user_id in joined.get(activity.pk, set()):
                notify(
                    [user_id],
                    f"Aktivitāte “{activity.title}” jau ir saplānota {when}, bet šis "
                    "laiks tev neder, tāpēc tu tajā nepiedalīsies.",
                    group,
                )
    return added


@transaction.atomic
def recalculate_group(group, now=None, joined=None):
    """Recalculate the times of all unconfirmed activities of a group (FR-27).

    Confirmed activities are never moved and their time is removed from the
    free time of their participants in all groups (FR-23). Members who became
    interested in a confirmed activity later can still join it (FR-32).
    Participants get notifications about new, changed or lost times (FR-29).

    `joined` maps an activity id to the users who have just shown interest in
    it; they are told if the already planned time does not suit them.
    """
    now = now or timezone.now()
    joined = joined or {}
    window, member_ids, availability = _build_availability(group, now)

    # Late joiners of confirmed activities are added before planning, so that
    # their new time is taken out of the free time used below.
    added_late = _join_confirmed(group, member_ids, availability, joined, now)
    if added_late:
        window, member_ids, availability = _build_availability(group, now)

    activities = list(
        group.activities.exclude(status=Activity.Status.CONFIRMED).prefetch_related(
            "responses"
        )
    )
    requests = {a.pk: _request_for(a, member_ids, window) for a in activities}

    result = schedule(list(requests.values()), availability, window)

    # Store the result, refresh statuses (FR-21) and send notifications (FR-29)
    for activity in activities:
        assignment = result.get(activity.pk)
        if assignment:
            change, added, removed = _store_assignment(activity, assignment)
            when = describe_time(assignment.start, assignment.end)
            interested = requests[activity.pk].participants
            if change == "created":
                notify(
                    assignment.participants,
                    f"Aktivitāte “{activity.title}” saplānota: {when}. Lūdzu apstiprini.",
                    group,
                )
            elif change == "changed":
                notify(
                    assignment.participants,
                    f"Aktivitātes “{activity.title}” laiks mainīts: {when}. "
                    "Lūdzu apstiprini vēlreiz.",
                    group,
                )
            elif added:
                notify(
                    added,
                    f"Tu esi pievienots aktivitātei “{activity.title}”: {when}.",
                    group,
                )

            # Interested people for whom this time does not work are informed.
            missing = interested - assignment.participants
            if change == "unchanged":
                missing = missing & joined.get(activity.pk, set())
            if missing:
                notify(
                    missing,
                    f"Aktivitāte “{activity.title}” saplānota {when}, bet šis laiks "
                    "tev neder, tāpēc tu tajā nepiedalīsies.",
                    group,
                )
            if removed & interested:
                notify(
                    removed & interested,
                    f"Aktivitātē “{activity.title}” vairs nevari piedalīties: "
                    f"laiks {when} tev vairs neder.",
                    group,
                )
            activity.status = Activity.Status.SCHEDULED
        else:
            old_event = ScheduledEvent.objects.filter(activity=activity).first()
            if old_event:
                notify(
                    old_event.participants.values_list("user_id", flat=True),
                    f"Aktivitāti “{activity.title}” vairs nevar saplānot.",
                    group,
                )
                old_event.delete()
            enough_interest = (
                len(requests[activity.pk].participants)
                >= requests[activity.pk].min_participants
            )
            activity.status = (
                Activity.Status.UNSCHEDULABLE
                if enough_interest
                else Activity.Status.PROPOSED
            )
        activity.save(update_fields=["status"])

    # The new confirmed time of a late joiner takes his time in other groups too.
    other_groups = Group.objects.filter(memberships__user_id__in=added_late).exclude(
        pk=group.pk
    ).distinct()
    for other in other_groups:
        recalculate_group(other, now=now)
    return result

def respond_and_replan(activity, user, interested, now=None):
    """Save a member's answer and recalculate the group (FR-17, FR-32).

    A member who becomes interested gets a notification if the activity is
    already planned at a time that does not suit him, or joins a confirmed
    activity if the time suits him.
    """
    was_interested = ActivityResponse.objects.filter(
        activity=activity, user=user, interested=True
    ).exists()
    response = respond(activity, user, interested)
    newly = interested and not was_interested
    recalculate_group(
        activity.group, now=now, joined={activity.pk: {user.pk}} if newly else None
    )
    return response

    
def recalculate_for_users(user_ids, now=None) -> None:
    """Recalculate every group of the given users (each group only once).

    Needed when time of these users becomes taken: unconfirmed activities in
    their other groups must move out of the way.
    """
    groups = Group.objects.filter(memberships__user_id__in=set(user_ids)).distinct()
    for group in groups:
        recalculate_group(group, now=now)


def recalculate_for_user(user, now=None) -> None:
    """Recalculate every group of the user (availability is shared, FR-15)."""
    recalculate_for_users([user.pk], now=now)


def explain_activity(activity, now=None):
    """Explain why an activity cannot be scheduled.

    Returns a Diagnosis, or None if the activity is not "unschedulable". Times
    already planned in the group are removed so that the explanation matches
    what the scheduler saw.
    """
    if activity.status != Activity.Status.UNSCHEDULABLE:
        return None
    now = now or timezone.now()
    group = activity.group
    window, member_ids, availability = _build_availability(group, now)

    planned = ScheduledParticipant.objects.filter(
        event__activity__group=group, event__end_at__gt=now
    ).select_related("event")
    for participant in planned:
        if participant.user_id in availability:
            availability[participant.user_id] = subtract_interval(
                availability[participant.user_id],
                (participant.event.start_at, participant.event.end_at),
            )

    return diagnose(_request_for(activity, member_ids, window), availability)


def alternative_slots(activity, now=None, count=3) -> list[dict]:
    """Other good times for an activity (read-only suggestions).

    Time taken by the group's other planned activities is excluded, and so is
    the current time of the activity. Only times with enough attendees are
    listed. Each item has the start, the end and the users who can or cannot attend.
    """
    now = now or timezone.now()
    window, member_ids, availability = _build_availability(activity.group, now)

    others = (
        ScheduledParticipant.objects.filter(
            event__activity__group=activity.group, event__end_at__gt=now
        )
        .exclude(event__activity=activity)
        .select_related("event")
    )
    for participant in others:
        if participant.user_id in availability:
            availability[participant.user_id] = subtract_interval(
                availability[participant.user_id],
                (participant.event.start_at, participant.event.end_at),
            )

    request = _request_for(activity, member_ids, window)
    current = ScheduledEvent.objects.filter(activity=activity).first()
    # One extra slot is requested because the current time is dropped below.
    slots = find_top_slots(
        request.participants,
        request.duration,
        availability,
        count=count + 1,
        until=request.deadline,
        allowed=request.allowed,
        required=request.required,
    )
    users = get_user_model().objects.in_bulk(request.participants)
    result = []
    for start, attendees in slots:
        if len(attendees) < request.min_participants:
            continue
        if current is not None and start == current.start_at:
            continue
        result.append(
            {
                "start": start,
                "end": start + request.duration,
                "attendees": [users[u] for u in sorted(attendees)],
                "missing": [users[u] for u in sorted(request.participants - attendees)],
            }
        )
        if len(result) == count:
            break
    return result


def _participant(event, user) -> ScheduledParticipant:
    if event.activity.status != Activity.Status.SCHEDULED:
        raise NotPending("Aktivitāte nav gaida apstiprinājumu.")
    try:
        return event.participants.get(user=user)
    except ScheduledParticipant.DoesNotExist:
        raise NotParticipant(f"{user} nepiedalās šajā aktivitātē")


@transaction.atomic
def confirm_event(event, user, now=None) -> ScheduledParticipant:
    """A participant confirms the time; when all confirm, the activity is confirmed (FR-31).

    A confirmed activity takes the time of its participants in every group, so
    their other groups are recalculated and conflicting plans move away.
    """
    participant = _participant(event, user)
    participant.confirmed = True
    participant.save(update_fields=["confirmed"])
    if not event.participants.exclude(confirmed=True).exists():
        activity = event.activity
        activity.status = Activity.Status.CONFIRMED
        activity.save(update_fields=["status"])
        user_ids = list(event.participants.values_list("user_id", flat=True))
        notify(
            user_ids,
            f"Aktivitāte “{activity.title}” apstiprināta: "
            f"{describe_time(event.start_at, event.end_at)}.",
            activity.group,
        )
        recalculate_for_users(user_ids, now=now)
    return participant


@transaction.atomic
def decline_event(event, user, now=None) -> None:
    """Declining counts as "not interested" and triggers a recalculation (FR-31).

    The organizer cannot decline: the activity needs him, so he has to delete it.
    """
    _participant(event, user)
    activity = event.activity
    if user.pk == activity.created_by_id:
        raise OrganizerCannotDecline("Organizētājs nevar atteikties no savas aktivitātes.")
    respond(activity, user, False)
    recalculate_group(activity.group, now=now)


def schedule_overview(group, user, now=None) -> list[dict]:
    """The group's scheduled times in chronological order (FR-28).

    For every event the interested people who cannot attend are listed too.
    """
    now = now or timezone.now()
    member_ids = set(
        Membership.objects.filter(group=group).values_list("user_id", flat=True)
    )
    events = (
        ScheduledEvent.objects.filter(activity__group=group, end_at__gt=now)
        .select_related("activity")
        .prefetch_related("participants__user", "activity__responses__user")
        .order_by("start_at")
    )
    items = []
    for event in events:
        participants = list(event.participants.all())
        attending = {p.user_id for p in participants}
        mine = next((p for p in participants if p.user_id == user.pk), None)
        missing = [
            r.user
            for r in event.activity.responses.all()
            if r.interested and r.user_id in member_ids and r.user_id not in attending
        ]
        items.append(
            {
                "event": event,
                "participants": participants,
                "missing": missing,
                "confirmed_count": sum(1 for p in participants if p.confirmed),
                "is_organizer": event.activity.created_by_id == user.pk,
                "can_answer": (
                    mine is not None
                    and mine.confirmed is None
                    and event.activity.status == Activity.Status.SCHEDULED
                ),
            }
        )
    return items


def group_free_time(group, now=None) -> dict:
    """Free time of all group members (after confirmed activities) for the heat map.

    Returns user id -> list of free intervals (empty for users without free time).
    """
    now = now or timezone.now()
    _, _, availability = _build_availability(group, now)
    return availability