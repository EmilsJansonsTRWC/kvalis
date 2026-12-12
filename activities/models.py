from django.conf import settings
from django.db import models

from groups.models import Group


class Activity(models.Model):
    """Grupas dalībnieka ierosināta aktivitāte (FR-16, FR-21)."""

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Ierosināta"
        SCHEDULED = "scheduled", "Saplānota"
        CONFIRMED = "confirmed", "Apstiprināta"
        UNSCHEDULABLE = "unschedulable", "Nav iespējams saplānot"

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="activities")
    title = models.CharField("nosaukums", max_length=150)
    description = models.TextField("apraksts", blank=True)
    duration_min = models.PositiveIntegerField("ilgums (min)")
    min_participants = models.PositiveSmallIntegerField(
        "minimālais dalībnieku skaits", default=2
    )
    deadline = models.DateTimeField("jānotiek līdz", null=True, blank=True)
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
    """Dalībnieka atbilde par aktivitāti: interesē vai neinteresē (FR-17)."""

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