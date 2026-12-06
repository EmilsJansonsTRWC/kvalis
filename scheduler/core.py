from dataclasses import dataclass
from datetime import datetime, timedelta

from availability.intervals import (
    Interval,
    intersect_intervals,
    merge_intervals,
    subtract_interval,
)


@dataclass(frozen=True)
class ActivityRequest:
    """Aktivitāte, kuru jāsaplāno."""

    id: int
    duration: timedelta
    participants: frozenset  # ieinteresēto lietotāju id
    min_participants: int


@dataclass(frozen=True)
class Assignment:
    """Plānotāja piešķirtais laiks aktivitātei."""

    activity_id: int
    start: datetime
    end: datetime
    participants: frozenset


def common_windows(participants, availability: dict) -> list[Interval]:
    """Laika posmi, kuros visi norādītie lietotāji ir brīvi vienlaikus."""
    windows = None
    for user in participants:
        slots = availability.get(user, [])
        windows = slots if windows is None else intersect_intervals(windows, slots)
        if not windows:
            return []
    return windows or []


def earliest_slot(request: ActivityRequest, availability: dict) -> Interval | None:
    """Agrākais intervāls, kurā aktivitāte ietilpst visiem dalībniekiem (FR-22)."""
    for start, end in common_windows(request.participants, availability):
        if end - start >= request.duration:
            return (start, start + request.duration)
    return None


def schedule(
    requests: list[ActivityRequest],
    availability: dict,
    window: Interval,
) -> dict[int, Assignment]:
    """Sadala aktivitātes laikā tā, lai tās notiktu pēc iespējas agrāk (FR-22 līdz FR-26).

    availability: lietotāja id -> brīvo intervālu saraksts.
    window: plānošanas horizonts (sākums, beigas).
    Atgriež: aktivitātes id -> piešķīrums. Ja aktivitātes id nav rezultātā,
    to nevar saplānot.
    """
    # Katram lietotājam: saplūdināts brīvais laiks, apgriezts līdz horizontam
    remaining = {
        user: intersect_intervals(merge_intervals(slots), [window])
        for user, slots in availability.items()
    }
    pending = [
        r
        for r in requests
        if r.participants and len(r.participants) >= r.min_participants
    ]
    assignments: dict[int, Assignment] = {}

    while pending:
        best = None
        for request in pending:
            slot = earliest_slot(request, remaining)
            if slot is None:
                continue
            # Agrākās beigas; ja vienādi, vairāk dalībnieku; tad mazākais id
            key = (slot[1], -len(request.participants), request.id)
            if best is None or key < best[0]:
                best = (key, request, slot)
        if best is None:
            break

        _, request, slot = best
        assignments[request.id] = Assignment(
            activity_id=request.id,
            start=slot[0],
            end=slot[1],
            participants=request.participants,
        )
        pending.remove(request)
        # Piešķirtais laiks vairs nav pieejams šiem dalībniekiem (FR-23)
        for user in request.participants:
            remaining[user] = subtract_interval(remaining[user], slot)

    return assignments