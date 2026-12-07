from datetime import date, datetime, time

from django.db import transaction
from django.utils import timezone

from .intervals import merge_intervals
from .models import AvailabilitySlot, RecurringAvailability

# Atsauces datums, lai laika intervālus varētu apvienot ar to pašu funkciju
_REF = date(2000, 1, 1)


class InvalidSlot(Exception):
    """Intervāls nav derīgs (nepareiza secība vai pagātnē)."""


class InvalidRule(Exception):
    """Atkārtotais noteikums nav derīgs."""


@transaction.atomic
def add_slot(user, start_at: datetime, end_at: datetime, now: datetime | None = None):
    """Pievieno pieejamības intervālu un apvieno to ar pārklājošajiem (FR-10 līdz FR-12)."""
    now = now or timezone.now()
    if end_at <= start_at:
        raise InvalidSlot("Beigu laikam jābūt vēlākam par sākuma laiku.")
    if end_at <= now:
        raise InvalidSlot("Intervāls nedrīkst būt pagātnē.")

    # Atrod visus šī lietotāja intervālus, kas pārklājas vai pieskaras jaunajam
    touching = list(
        AvailabilitySlot.objects.filter(
            user=user, start_at__lte=end_at, end_at__gte=start_at
        )
    )
    intervals = [(s.start_at, s.end_at) for s in touching] + [(start_at, end_at)]
    ((merged_start, merged_end),) = merge_intervals(intervals)

    AvailabilitySlot.objects.filter(pk__in=[s.pk for s in touching]).delete()
    return AvailabilitySlot.objects.create(
        user=user, start_at=merged_start, end_at=merged_end
    )


def delete_slot(user, slot_id: int) -> bool:
    """Dzēš lietotāja intervālu (FR-13). Citu lietotāju intervālus dzēst nevar."""
    deleted, _ = AvailabilitySlot.objects.filter(pk=slot_id, user=user).delete()
    return deleted > 0


@transaction.atomic
def add_rule(user, weekday: int, start_time: time, end_time: time):
    """Pievieno atkārtotu nedēļas noteikumu un apvieno to ar pārklājošajiem."""
    if weekday not in range(7):
        raise InvalidRule("Nepareiza nedēļas diena.")
    if end_time <= start_time:
        raise InvalidRule("Beigu laikam jābūt vēlākam par sākuma laiku.")

    touching = list(
        RecurringAvailability.objects.filter(
            user=user, weekday=weekday, start_time__lte=end_time, end_time__gte=start_time
        )
    )
    intervals = [
        (datetime.combine(_REF, r.start_time), datetime.combine(_REF, r.end_time))
        for r in touching
    ] + [(datetime.combine(_REF, start_time), datetime.combine(_REF, end_time))]
    ((merged_start, merged_end),) = merge_intervals(intervals)

    RecurringAvailability.objects.filter(pk__in=[r.pk for r in touching]).delete()
    return RecurringAvailability.objects.create(
        user=user,
        weekday=weekday,
        start_time=merged_start.time(),
        end_time=merged_end.time(),
    )


def delete_rule(user, rule_id: int) -> bool:
    """Dzēš lietotāja noteikumu. Citu lietotāju noteikumus dzēst nevar."""
    deleted, _ = RecurringAvailability.objects.filter(pk=rule_id, user=user).delete()
    return deleted > 0