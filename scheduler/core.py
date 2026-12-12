from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from availability.intervals import (
    Interval,
    intersect_intervals,
    merge_intervals,
    subtract_interval,
)

# Aktivitātēm bez termiņa: lielākais iespējamais laiks, lai tās tiktu kārtotas pēdējās
NO_DEADLINE = datetime.max.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class ActivityRequest:
    """Aktivitāte, kuru jāsaplāno."""

    id: int
    duration: timedelta
    participants: frozenset  # ieinteresēto lietotāju id
    min_participants: int  # cik dalībnieku pietiek, lai aktivitāti rīkotu
    deadline: datetime | None = None  # vēlākais laiks, kad aktivitātei jābeidzas


@dataclass(frozen=True)
class Assignment:
    """Plānotāja piešķirtais laiks aktivitātei."""

    activity_id: int
    start: datetime
    end: datetime
    participants: frozenset  # dalībnieki, kas šajā laikā var piedalīties


def find_best_slot(participants, duration: timedelta, availability: dict, until=None):
    """Atrod laiku, kad vienlaikus var piedalīties vislielākais skaits dalībnieku.

    Dalībnieks var piedalīties, ja kāds viņa brīvais intervāls [a, b) satur visu
    aktivitāti, tas ir, ja aktivitātes sākums s atrodas intervālā [a, b - ilgums].
    Uzdevums ir atrast punktu s, kurā pārklājas visvairāk šādu intervālu; ja tādu
    punktu ir vairāki, tiek ņemts agrākais (FR-22, FR-25).

    until: ja norādīts, aktivitātei jābeidzas ne vēlāk par šo laiku (termiņš).
    Atgriež (sākums, dalībnieku kopa) vai None, ja neviens nevar piedalīties.
    """
    events = []
    for user in participants:
        for start, end in availability.get(user, []):
            if until is not None:
                end = min(end, until)
            if end - start >= duration:
                events.append((start, 0, user))  # sākuma pozīciju diapazons atveras
                events.append((end - duration, 1, user))  # un aizveras
    # Vienā laikā sākumi tiek apstrādāti pirms beigām, jo diapazoni ir slēgti
    events.sort(key=lambda event: (event[0], event[1]))

    active: Counter = Counter()
    best_count = 0
    best = None
    for moment, kind, user in events:
        if kind == 0:
            active[user] += 1
            if len(active) > best_count:  # stingri lielāks, tātad agrākais laiks uzvar
                best_count = len(active)
                best = (moment, frozenset(active))
        else:
            active[user] -= 1
            if active[user] == 0:
                del active[user]
    return best


def best_slot(request: ActivityRequest, availability: dict):
    """Labākais laiks aktivitātei vai None, ja netiek sasniegts minimālais skaits.

    Atgriež (sākums, beigas, dalībnieku kopa).
    """
    found = find_best_slot(
        request.participants, request.duration, availability, until=request.deadline
    )
    if found is None or len(found[1]) < request.min_participants:
        return None
    start, attendees = found
    return start, start + request.duration, attendees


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

    Kārtība: vispirms aktivitātes ar tuvāko termiņu, tad tās, kas beidzas agrāk,
    tad ar vairāk dalībniekiem, tad pēc id.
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
            slot = best_slot(request, remaining)
            if slot is None:
                continue
            start, end, attendees = slot
            key = (request.deadline or NO_DEADLINE, end, -len(attendees), request.id)
            if best is None or key < best[0]:
                best = (key, request, slot)
        if best is None:
            break

        _, request, (start, end, attendees) = best
        assignments[request.id] = Assignment(
            activity_id=request.id, start=start, end=end, participants=attendees
        )
        pending.remove(request)
        # Piešķirtais laiks vairs nav pieejams tiem, kas piedalīsies (FR-23);
        # tie, kas nepiedalās, paliek brīvi citām aktivitātēm
        for user in attendees:
            remaining[user] = subtract_interval(remaining[user], (start, end))

    return assignments