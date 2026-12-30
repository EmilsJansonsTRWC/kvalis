"""Models for free time: one-off slots and weekly rules.

A user's availability is stored once and is valid in all of his groups
(FR-15). Two kinds of records exist:
  * AvailabilitySlot      - one concrete interval (e.g. 2027-01-05 18:00-21:00)
  * RecurringAvailability - a rule that repeats every week (the "typical week")
The scheduler combines both kinds (see week.free_intervals).
"""
from datetime import time

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class AvailabilitySlot(models.Model):
    """A time interval when the user is free; valid in all his groups (FR-15)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="availability_slots",
    )
    start_at = models.DateTimeField("sākums")
    end_at = models.DateTimeField("beigas")

    class Meta:
        ordering = ["start_at"]
        # The database itself refuses an interval that ends before it starts,
        # even if the check in the service layer is bypassed.
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="slot_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user}: {self.start_at} - {self.end_at}"


class RecurringAvailability(models.Model):
    """Free time that repeats every week, e.g. "every Tuesday 18:00-22:00".

    An end time of 00:00 means that the rule lasts until the end of the day.
    """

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
        # End must be after start, except 00:00 which means "midnight at the
        # end of the day" (otherwise a rule could not reach the end of a day).
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")) | Q(end_time=time(0, 0)),
                name="rule_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user}: {self.get_weekday_display()} {self.start_time}-{self.end_time}"
