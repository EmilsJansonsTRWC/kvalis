from django.conf import settings
from django.db import models

from activities.models import Activity


class ScheduledEvent(models.Model):
    """Plānotāja aktivitātei piešķirtais laiks."""

    activity = models.OneToOneField(
        Activity, on_delete=models.CASCADE, related_name="event"
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    calculated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_at"]


class ScheduledParticipant(models.Model):
    """Dalībnieks saplānotajā aktivitātē un viņa apstiprinājums.

    confirmed: None = vēl nav atbildējis, True = apstiprinājis (FR-31).
    """

    event = models.ForeignKey(
        ScheduledEvent, on_delete=models.CASCADE, related_name="participants"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scheduled_participations",
    )
    confirmed = models.BooleanField(null=True, default=None)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"], name="unique_event_participant"
            )
        ]