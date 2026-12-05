from datetime import datetime

from django.db import transaction
from django.utils import timezone

from .intervals import merge_intervals
from .models import AvailabilitySlot


class InvalidSlot(Exception):
    """Intervāls nav derīgs (nepareiza secība vai pagātnē)."""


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