from django.conf import settings
from django.db import models
from django.db.models import F, Q


class AvailabilitySlot(models.Model):
    """Laika intervāls, kad lietotājs ir brīvs. Der visās viņa grupās (FR-15)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="availability_slots",
    )
    start_at = models.DateTimeField("sākums")
    end_at = models.DateTimeField("beigas")

    class Meta:
        ordering = ["start_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="slot_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user}: {self.start_at} - {self.end_at}"