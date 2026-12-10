from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from scheduler.ical import (
    CalendarEvent,
    build_calendar,
    escape_text,
    fold_line,
    format_utc,
)

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)


def make_event(**overrides):
    params = {
        "uid": "event-1@timesync",
        "summary": "Boulings",
        "start": datetime(2030, 1, 10, 9, 0, tzinfo=timezone.utc),
        "end": datetime(2030, 1, 10, 11, 0, tzinfo=timezone.utc),
    }
    params.update(overrides)
    return CalendarEvent(**params)


def test_escape_text_escapes_special_characters():
    assert escape_text("a,b;c\\d") == "a\\,b\\;c\\\\d"


def test_escape_text_converts_newlines():
    assert escape_text("viens\ndivi\r\ntrīs") == "viens\\ndivi\\ntrīs"


def test_format_utc_converts_timezone():
    moment = datetime(2030, 1, 10, 11, 0, tzinfo=ZoneInfo("Europe/Riga"))
    assert format_utc(moment) == "20300110T090000Z"


def test_short_line_is_not_folded():
    assert fold_line("SUMMARY:Boulings") == "SUMMARY:Boulings"


def test_long_line_is_folded_within_75_bytes():
    folded = fold_line("SUMMARY:" + "ā" * 100)
    assert all(len(part.encode("utf-8")) <= 75 for part in folded.split("\r\n"))
    assert all(part.startswith(" ") for part in folded.split("\r\n")[1:])


def test_folding_is_reversible():
    original = "DESCRIPTION:" + "Ķirbju vakars, " * 20
    assert fold_line(original).replace("\r\n ", "") == original


def test_calendar_has_required_structure():
    text = build_calendar([make_event()], NOW)
    lines = text.split("\r\n")
    assert text.endswith("\r\n")
    assert lines[0] == "BEGIN:VCALENDAR"
    assert lines[-2] == "END:VCALENDAR"
    assert "VERSION:2.0" in lines
    assert "UID:event-1@timesync" in lines
    assert "DTSTAMP:20300101T120000Z" in lines
    assert "DTSTART:20300110T090000Z" in lines
    assert "DTEND:20300110T110000Z" in lines
    assert "SUMMARY:Boulings" in lines


def test_summary_is_escaped():
    text = build_calendar([make_event(summary="Kafija, kūkas")], NOW)
    assert "SUMMARY:Kafija\\, kūkas" in text


def test_tentative_and_confirmed_status():
    assert "STATUS:TENTATIVE" in build_calendar([make_event(tentative=True)], NOW)
    assert "STATUS:CONFIRMED" in build_calendar([make_event()], NOW)


def test_empty_calendar_has_no_events():
    text = build_calendar([], NOW)
    assert "BEGIN:VEVENT" not in text
    assert "BEGIN:VCALENDAR" in text


def test_description_is_omitted_when_empty():
    assert "DESCRIPTION" not in build_calendar([make_event()], NOW)
    assert "DESCRIPTION:Grupa" in build_calendar([make_event(description="Grupa")], NOW)


def test_no_line_exceeds_75_bytes():
    text = build_calendar([make_event(summary="Ļoti garš nosaukums " * 10)], NOW)
    assert all(len(line.encode("utf-8")) <= 75 for line in text.split("\r\n"))