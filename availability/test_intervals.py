from datetime import datetime, timezone

from availability.intervals import merge_intervals


def dt(day, hour):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def test_empty_list_returns_empty():
    assert merge_intervals([]) == []


def test_overlapping_intervals_are_merged():
    result = merge_intervals([(dt(1, 9), dt(1, 12)), (dt(1, 11), dt(1, 14))])
    assert result == [(dt(1, 9), dt(1, 14))]


def test_adjacent_intervals_are_merged():
    result = merge_intervals([(dt(1, 9), dt(1, 12)), (dt(1, 12), dt(1, 14))])
    assert result == [(dt(1, 9), dt(1, 14))]


def test_disjoint_intervals_stay_separate():
    result = merge_intervals([(dt(1, 9), dt(1, 10)), (dt(1, 12), dt(1, 13))])
    assert result == [(dt(1, 9), dt(1, 10)), (dt(1, 12), dt(1, 13))]


def test_contained_interval_is_absorbed():
    result = merge_intervals([(dt(1, 9), dt(1, 18)), (dt(1, 11), dt(1, 12))])
    assert result == [(dt(1, 9), dt(1, 18))]


def test_unsorted_input_is_handled():
    result = merge_intervals([(dt(1, 12), dt(1, 14)), (dt(1, 9), dt(1, 12))])
    assert result == [(dt(1, 9), dt(1, 14))]