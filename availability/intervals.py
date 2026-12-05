from datetime import datetime

Interval = tuple[datetime, datetime]


def merge_intervals(intervals: list[Interval]) -> list[Interval]:
    """Apvieno pārklājošos un blakus esošus intervālus (FR-12).

    Ieejas saraksts var būt jebkādā secībā. Rezultāts ir sakārtots pēc
    sākuma laika, un tajā intervāli nepārklājas un nepieskaras viens otram.
    """
    merged: list[Interval] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            last_start, last_end = merged[-1]
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged