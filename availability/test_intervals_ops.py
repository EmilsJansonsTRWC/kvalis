from datetime import datetime, timezone

from availability.intervals import intersect_intervals, subtract_interval


def dt(hour, day=1):
    return datetime(2030, 1, day, hour, 0, tzinfo=timezone.utc)


def test_intersect_partial_overlap():
    result = intersect_intervals([(dt(9), dt(12))], [(dt(11), dt(14))])
    assert result == [(dt(11), dt(12))]


def test_intersect_no_overlap():
    assert intersect_intervals([(dt(9), dt(10))], [(dt(11), dt(12))]) == []


def test_intersect_touching_is_empty():
    assert intersect_intervals([(dt(9), dt(10))], [(dt(10), dt(11))]) == []


def test_intersect_multiple_pieces():
    a = [(dt(9), dt(13))]
    b = [(dt(8), dt(10)), (dt(12), dt(15))]
    assert intersect_intervals(a, b) == [(dt(9), dt(10)), (dt(12), dt(13))]


def test_subtract_from_middle_splits_interval():
    result = subtract_interval([(dt(9), dt(17))], (dt(12), dt(13)))
    assert result == [(dt(9), dt(12)), (dt(13), dt(17))]


def test_subtract_at_start():
    result = subtract_interval([(dt(9), dt(17))], (dt(9), dt(11)))
    assert result == [(dt(11), dt(17))]


def test_subtract_whole_interval_removes_it():
    assert subtract_interval([(dt(9), dt(10))], (dt(8), dt(11))) == []


def test_subtract_non_overlapping_keeps_all():
    result = subtract_interval([(dt(9), dt(10))], (dt(12), dt(13)))
    assert result == [(dt(9), dt(10))]