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


class RecurringAvailability(models.Model):
    """Katru nedēļu atkārtots brīvais laiks, piemēram, "katru otrdienu 18:00-22:00"."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Pirmdiena"
        TUESDAY = 1, "Otrdiena"
        WEDNESDAY = 2, "Trešdiena"
        THURSDAY = 3, "Ceturtdiena"
        FRIDAY = 4, "Piektdiena"
        SATURDAY = 5, "Sestdiena"
        SUNDAY = 6, "Svētdiena"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recurring_rules",
    )
    weekday = models.PositiveSmallIntegerField("diena", choices=Weekday.choices)
    start_time = models.TimeField("sākums")
    end_time = models.TimeField("beigas")

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="rule_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user}: {self.get_weekday_display()} {self.start_time}-{self.end_time}"