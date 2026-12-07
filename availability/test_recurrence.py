from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from availability.recurrence import expand_weekly

RIGA = ZoneInfo("Europe/Riga")
UTC = timezone.utc
TUESDAY = 1


def test_no_rules_gives_no_intervals():
    window = (datetime(2030, 1, 1, tzinfo=UTC), datetime(2030, 1, 15, tzinfo=UTC))
    assert expand_weekly([], window, RIGA) == []


def test_weekly_rule_repeats_each_week():
    # 2030-01-01 ir otrdiena
    window = (datetime(2030, 1, 1, tzinfo=UTC), datetime(2030, 1, 15, tzinfo=UTC))
    result = expand_weekly([(TUESDAY, time(18), time(22))], window, RIGA)
    assert result == [
        (datetime(2030, 1, 1, 18, tzinfo=RIGA), datetime(2030, 1, 1, 22, tzinfo=RIGA)),
        (datetime(2030, 1, 8, 18, tzinfo=RIGA), datetime(2030, 1, 8, 22, tzinfo=RIGA)),
    ]


def test_interval_is_clipped_to_window_start():
    window = (datetime(2030, 1, 1, 16, 30, tzinfo=UTC), datetime(2030, 1, 8, tzinfo=UTC))
    result = expand_weekly([(TUESDAY, time(18), time(22))], window, RIGA)
    assert result[0] == (window[0], datetime(2030, 1, 1, 22, tzinfo=RIGA))


def test_daylight_saving_time_is_respected():
    # 2030-07-03 ir trešdiena; vasarā Rīga ir UTC+3, tātad 18:00 = 15:00 UTC
    window = (datetime(2030, 7, 1, tzinfo=UTC), datetime(2030, 7, 8, tzinfo=UTC))
    result = expand_weekly([(2, time(18), time(20))], window, RIGA)
    assert len(result) == 1
    assert result[0][0] == datetime(2030, 7, 3, 15, 0, tzinfo=UTC)


def test_multiple_weekdays():
    window = (datetime(2030, 1, 1, tzinfo=UTC), datetime(2030, 1, 7, tzinfo=UTC))
    rules = [(TUESDAY, time(9), time(10)), (3, time(9), time(10))]
    result = expand_weekly(rules, window, RIGA)
    assert [r[0].day for r in result] == [1, 3]


def test_overlapping_rules_are_merged():
    window = (datetime(2030, 1, 1, tzinfo=UTC), datetime(2030, 1, 2, tzinfo=UTC))
    rules = [(TUESDAY, time(18), time(20)), (TUESDAY, time(19), time(22))]
    result = expand_weekly(rules, window, RIGA)
    assert result == [
        (datetime(2030, 1, 1, 18, tzinfo=RIGA), datetime(2030, 1, 1, 22, tzinfo=RIGA))
    ]