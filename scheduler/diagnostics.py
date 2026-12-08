from dataclasses import dataclass, replace
from datetime import timedelta

from availability.intervals import Interval

from .core import ActivityRequest, common_windows, earliest_slot


@dataclass(frozen=True)
class Diagnosis:
    """Skaidrojums, kāpēc aktivitāti nevar saplānot."""

    activity_id: int
    no_availability: frozenset  # dalībnieki, kuriem horizontā nav neviena brīva laika
    longest_common: timedelta  # garākais laiks, kad visi dalībnieki ir brīvi vienlaikus
    shortfall: timedelta  # par cik tas ir īsāks nekā vajadzīgais ilgums (0, ja pietiek)
    blockers: dict  # dalībnieka id -> agrākais laiks, ja šis dalībnieks nepiedalītos


def diagnose(request: ActivityRequest, availability: dict) -> Diagnosis:
    """Izskaidro, kāpēc aktivitātei neizdodas atrast kopīgu laiku.

    availability: lietotāja id -> atlikušais brīvais laiks (pēc jau piešķirtajām
    aktivitātēm). Dalībnieks ir "traucētājs", ja bez viņa aktivitāti varētu
    saplānot un joprojām tiktu sasniegts minimālais dalībnieku skaits.
    """
    users = request.participants

    no_availability = frozenset(u for u in users if not availability.get(u))

    longest = max(
        (end - start for start, end in common_windows(users, availability)),
        default=timedelta(0),
    )
    shortfall = max(request.duration - longest, timedelta(0))

    blockers: dict[int, Interval] = {}
    if len(users) - 1 >= request.min_participants:
        for user in sorted(users):
            smaller = replace(request, participants=users - {user})
            slot = earliest_slot(smaller, availability)
            if slot is not None:
                blockers[user] = slot

    return Diagnosis(
        activity_id=request.id,
        no_availability=no_availability,
        longest_common=longest,
        shortfall=shortfall,
        blockers=blockers,
    )