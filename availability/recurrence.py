from datetime import datetime, time, timedelta, tzinfo

from .intervals import Interval, merge_intervals

# Noteikums: (nedēļas diena 0=pirmdiena..6=svētdiena, sākuma laiks, beigu laiks)
Rule = tuple[int, time, time]


def expand_weekly(
    rules: list[Rule], window: Interval, tz: tzinfo
) -> list[Interval]:
    """Pārvērš nedēļas noteikumus konkrētos intervālos plānošanas horizontā.

    Laiki tiek interpretēti norādītajā laika joslā (tā tiek ņemts vērā vasaras
    un ziemas laiks). Rezultāts tiek apgriezts līdz horizontam un sakārtots.
    """
    window_start, window_end = window
    result: list[Interval] = []
    day = window_start.astimezone(tz).date()
    last_day = window_end.astimezone(tz).date()

    while day <= last_day:
        for weekday, start, end in rules:
            if day.weekday() != weekday:
                continue
            slot_start = max(datetime.combine(day, start, tzinfo=tz), window_start)
            slot_end = min(datetime.combine(day, end, tzinfo=tz), window_end)
            if slot_start < slot_end:
                result.append((slot_start, slot_end))
        day += timedelta(days=1)

    return merge_intervals(result)