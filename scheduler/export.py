from django.utils import timezone

from activities.models import Activity

from .ical import CalendarEvent
from .models import ScheduledParticipant


def events_for_user(user, group=None, now=None) -> list[CalendarEvent]:
    """Lietotāja nākotnes notikumi eksportam (visās grupās vai vienā grupā, FR-30)."""
    now = now or timezone.now()
    participations = (
        ScheduledParticipant.objects.filter(user=user, event__end_at__gt=now)
        .select_related("event__activity__group")
        .order_by("event__start_at")
    )
    if group is not None:
        participations = participations.filter(event__activity__group=group)

    events = []
    for participation in participations:
        event = participation.event
        activity = event.activity
        description = [f"Grupa: {activity.group.name}"]
        if activity.description:
            description.append(activity.description)
        events.append(
            CalendarEvent(
                uid=f"event-{event.pk}@timesync",
                summary=activity.title,
                start=event.start_at,
                end=event.end_at,
                description="\n".join(description),
                tentative=activity.status != Activity.Status.CONFIRMED,
            )
        )
    return events