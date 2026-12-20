from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest

from availability.recurrence import expand_daily
from availability.timegrid import align_inward, ceil_to_slot, floor_to_slot, is_aligned

UTC = timezone.utc
RIGA = ZoneInfo("Europe/Riga")


def dt(hour, day=10, minute=0):
    return datetime(2030, 1, day, hour, minute, tzinfo=UTC)


def test_floor_and_ceil():
    moment = dt(9, minute=40)
    assert floor_to_slot(moment) == dt(9, minute=30)
    assert ceil_to_slot(moment) == dt(10)
    assert ceil_to_slot(dt(9, minute=30)) == dt(9, minute=30)
    assert floor_to_slot(dt(9, minute=29)) == dt(9)


def test_is_aligned():
    assert is_aligned(dt(9)) and is_aligned(dt(9, minute=30))
    assert not is_aligned(dt(9, minute=15))
    assert not is_aligned(dt(9).replace(second=1))


def test_align_inward_shrinks_the_interval():
    result = align_inward(dt(9, minute=10), dt(11, minute=50))
    assert result == (dt(9, minute=30), dt(11, minute=30))


def test_align_inward_can_become_empty():
    assert align_inward(dt(9, minute=10), dt(9, minute=40)) is None


def test_expand_daily_creates_one_interval_per_day():
    window = (dt(0, 1), dt(0, 4))
    result = expand_daily(time(14), time(17), window, RIGA)
    assert len(result) == 3
    assert result[0] == (
        datetime(2030, 1, 1, 14, tzinfo=RIGA),
        datetime(2030, 1, 1, 17, tzinfo=RIGA),
    )


def test_expand_daily_across_midnight():
    window = (dt(0, 1), dt(0, 3))
    result = expand_daily(time(22), time(2), window, RIGA)
    assert (
        datetime(2030, 1, 1, 22, tzinfo=RIGA),
        datetime(2030, 1, 2, 2, tzinfo=RIGA),
    ) in result


def test_expand_daily_keeps_window_that_started_before_the_horizon():
    start = datetime(2030, 1, 2, 1, 0, tzinfo=RIGA)
    result = expand_daily(time(22), time(2), (start, start + timedelta_day()), RIGA)
    assert result[0] == (start, datetime(2030, 1, 2, 2, tzinfo=RIGA))


def timedelta_day():
    from datetime import timedelta

    return timedelta(days=1)


def test_expand_daily_rejects_zero_length_window():
    with pytest.raises(ValueError):
        expand_daily(time(9), time(9), (dt(0, 1), dt(0, 3)), RIGA)