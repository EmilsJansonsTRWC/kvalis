from dataclasses import dataclass
from datetime import datetime

from .core import ActivityRequest, find_best_slot


@dataclass(frozen=True)
class Diagnosis:
    """Skaidrojums, kāpēc aktivitāti nevar saplānot."""

    activity_id: int
    needed: int  # minimālais dalībnieku skaits
    best_attendance: int  # lielākais skaits, kas var piedalīties vienlaikus
    best_start: datetime | None  # laiks, kurā piedalīties var visvairāk
    best_end: datetime | None
    attendees: frozenset  # kas var piedalīties labākajā laikā
    absent: frozenset  # ieinteresētie, kas labākajā laikā nevar piedalīties
    no_availability: frozenset  # dalībnieki, kuriem horizontā nav neviena brīva laika
    deadline: datetime | None = None  # aktivitātes termiņš (ja ir)

    @property
    def shortfall(self) -> int:
        """Cik dalībnieku trūkst līdz minimumam."""
        return max(self.needed - self.best_attendance, 0)


def diagnose(request: ActivityRequest, availability: dict) -> Diagnosis:
    """Izskaidro, kāpēc aktivitātei neizdodas atrast laiku ar pietiekamu dalībnieku skaitu.

    availability: lietotāja id -> atlikušais brīvais laiks (pēc jau piešķirtajām
    aktivitātēm). Tiek ņemts vērā aktivitātes termiņš. Tiek parādīts labākais
    atrastais laiks un tie dalībnieki, kuri tajā nevar piedalīties.
    """
    users = request.participants
    found = find_best_slot(
        users, request.duration, availability, until=request.deadline
    )
    if found is None:
        best_start, best_end, attendees = None, None, frozenset()
    else:
        best_start, attendees = found
        best_end = best_start + request.duration

    return Diagnosis(
        activity_id=request.id,
        needed=request.min_participants,
        best_attendance=len(attendees),
        best_start=best_start,
        best_end=best_end,
        attendees=attendees,
        absent=users - attendees,
        no_availability=frozenset(u for u in users if not availability.get(u)),
        deadline=request.deadline,
    )