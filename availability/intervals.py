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
    
def intersect_intervals(a: list[Interval], b: list[Interval]) -> list[Interval]:
    """Divu sakārtotu, nepārklājošos intervālu sarakstu šķēlums."""
    result: list[Interval] = []
    i = j = 0
    while i < len(a) and j < len(b):
        start = max(a[i][0], b[j][0])
        end = min(a[i][1], b[j][1])
        if start < end:
            result.append((start, end))
        # Virzāmies tālāk tajā sarakstā, kur intervāls beidzas agrāk
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return result


def subtract_interval(intervals: list[Interval], cut: Interval) -> list[Interval]:
    """Izņem intervālu `cut` no intervālu saraksta (vienu intervālu var sadalīt divos)."""
    cut_start, cut_end = cut
    result: list[Interval] = []
    for start, end in intervals:
        if end <= cut_start or start >= cut_end:
            result.append((start, end))
            continue
        if start < cut_start:
            result.append((start, cut_start))
        if end > cut_end:
            result.append((cut_end, end))
    return result