"""Models for activities and the responses to them."""
from django.conf import settings
from django.db import models

from groups.models import Group


class Activity(models.Model):
    """An activity proposed by a group member (FR-16, FR-21)."""

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Ierosināta"
        SCHEDULED = "scheduled", "Saplānota"
        CONFIRMED = "confirmed", "Apstiprināta"
        UNSCHEDULABLE = "unschedulable", "Nav iespējams saplānot"

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="activities")
    title = models.CharField("nosaukums", max_length=150)
    description = models.TextField("apraksts", blank=True)
    duration_min = models.PositiveIntegerField("ilgums (min)")
    # Optional: when empty, everybody who is interested must be able to attend.
    min_participants = models.PositiveSmallIntegerField(
        "minimālais dalībnieku skaits", null=True, blank=True
    )
    deadline = models.DateTimeField("jānotiek līdz", null=True, blank=True)
    # Optional: plan as soon as enough people can attend, but wait for more
    # attendees at most this many days (None = look at the whole horizon).
    max_wait_days = models.PositiveSmallIntegerField(
        "gaidīt papildu dalībniekus (dienas)", null=True, blank=True
    )
    # Optional daily time window in which the activity may take place.
    # If window_end <= window_start the window crosses midnight (e.g. 22:00-02:00).
    window_start = models.TimeField("dienas laika sākums", null=True, blank=True)
    window_end = models.TimeField("dienas laika beigas", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_activities",
    )
    status = models.CharField(
        max_length=15, choices=Status.choices, default=Status.PROPOSED
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.title


class ActivityResponse(models.Model):
    """A member's answer about an activity: interested or not (FR-17)."""

    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name="responses"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activity_responses",
    )
    interested = models.BooleanField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["activity", "user"], name="unique_activity_response"
            )
        ]