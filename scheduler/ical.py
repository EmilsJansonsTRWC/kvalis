from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class CalendarEvent:
    """Notikums, ko eksportē iCalendar formātā."""

    uid: str
    summary: str
    start: datetime
    end: datetime
    description: str = ""
    tentative: bool = False  # True: laiks vēl nav apstiprināts


def escape_text(text: str) -> str:
    """Izsargā īpašās rakstzīmes iCalendar teksta vērtībās (RFC 5545, 3.3.11)."""
    text = text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")


def format_utc(moment: datetime) -> str:
    """Laiks UTC formātā, piemēram, 20300110T090000Z."""
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def fold_line(line: str, limit: int = 75) -> str:
    """Sadala garu rindu daļās ne garākās par 75 baitiem (RFC 5545, 3.1).

    Turpinājuma rindas sākas ar atstarpi. UTF-8 rakstzīme netiek sadalīta.
    """
    parts: list[str] = []
    current = ""
    current_bytes = 0
    for char in line:
        size = len(char.encode("utf-8"))
        if current_bytes + size > limit:
            parts.append(current)
            current = " "
            current_bytes = 1
        current += char
        current_bytes += size
    parts.append(current)
    return "\r\n".join(parts)


def build_calendar(events: list[CalendarEvent], now: datetime, name: str = "TimeSync") -> str:
    """Izveido pilnu iCalendar (.ics) faila saturu."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TimeSync//LV//",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_text(name)}",
    ]
    for event in events:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{event.uid}",
            f"DTSTAMP:{format_utc(now)}",
            f"DTSTART:{format_utc(event.start)}",
            f"DTEND:{format_utc(event.end)}",
            f"SUMMARY:{escape_text(event.summary)}",
        ]
        if event.description:
            lines.append(f"DESCRIPTION:{escape_text(event.description)}")
        lines.append("STATUS:TENTATIVE" if event.tentative else "STATUS:CONFIRMED")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"