from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from availability.grid import (
    FIRST_HOUR,
    build_heatmap,
    build_week_grid,
    cell_bounds,
    monday_of,
    overlap_fraction,
    parse_week,
    to_rows,
    week_window,
)

RIGA = ZoneInfo("Europe/Riga")
UTC = timezone.utc
MONDAY = date(2030, 1, 7)  # 2030. gada 7. janvāris ir pirmdiena


def utc(day, hour, minute=0):
    return datetime(2030, 1, day, hour, minute, tzinfo=UTC)


def test_monday_of_midweek_day():
    assert monday_of(date(2030, 1, 10)) == MONDAY


def test_monday_of_monday_is_itself():
    assert monday_of(MONDAY) == MONDAY


def test_parse_week_valid_date():
    assert parse_week("2030-01-10", date(2030, 1, 16)) == MONDAY


def test_parse_week_invalid_falls_back_to_current_week():
    assert parse_week("abc", date(2030, 1, 16)) == date(2030, 1, 14)


def test_parse_week_missing_falls_back_to_current_week():
    assert parse_week(None, date(2030, 1, 16)) == date(2030, 1, 14)


def test_cell_bounds_converts_to_utc():
    assert cell_bounds(MONDAY, 9, RIGA) == (utc(7, 7), utc(7, 8))


def test_cell_bounds_last_hour_ends_at_midnight():
    assert cell_bounds(MONDAY, 23, RIGA) == (utc(7, 21), utc(7, 22))


def test_cell_bounds_respects_daylight_saving_time():
    # 2030. gada 31. martā Rīgā sākas vasaras laiks; pusdienlaikā tas ir UTC+3
    start, end = cell_bounds(date(2030, 3, 31), 12, RIGA)
    assert start == datetime(2030, 3, 31, 9, tzinfo=UTC)
    assert end == datetime(2030, 3, 31, 10, tzinfo=UTC)


def test_overlap_fraction_half_covered():
    assert overlap_fraction([(utc(7, 9), utc(7, 9, 30))], utc(7, 9), utc(7, 10)) == 0.5


def test_overlap_fraction_fully_covered():
    assert overlap_fraction([(utc(7, 8), utc(7, 11))], utc(7, 9), utc(7, 10)) == 1.0


def test_overlap_fraction_not_covered():
    assert overlap_fraction([(utc(7, 12), utc(7, 13))], utc(7, 9), utc(7, 10)) == 0.0


def test_overlap_fraction_handles_other_timezones():
    interval = (
        datetime(2030, 1, 7, 11, tzinfo=RIGA),  # 09:00 UTC
        datetime(2030, 1, 7, 12, tzinfo=RIGA),  # 10:00 UTC
    )
    assert overlap_fraction([interval], utc(7, 9), utc(7, 10)) == 1.0


def test_week_window_covers_seven_days():
    assert week_window(MONDAY, RIGA) == (utc(6, 22), utc(13, 22))


def test_week_grid_marks_free_hours():
    # Pirmdiena 18:00-20:00 Rīgā ir 16:00-18:00 UTC
    grid = build_week_grid([(utc(7, 16), utc(7, 18))], MONDAY, RIGA)
    assert len(grid) == 18
    assert all(len(row) == 7 for row in grid)
    assert grid[18 - FIRST_HOUR][0] == 1.0
    assert grid[19 - FIRST_HOUR][0] == 1.0
    assert grid[20 - FIRST_HOUR][0] == 0.0
    assert grid[18 - FIRST_HOUR][1] == 0.0


def test_week_grid_without_intervals_is_empty():
    grid = build_week_grid([], MONDAY, RIGA)
    assert all(value == 0.0 for row in grid for value in row)


def test_heatmap_counts_users_free_for_whole_hour():
    both = [(utc(7, 16), utc(7, 18))]
    one = [(utc(7, 16), utc(7, 17))]
    grid = build_heatmap({1: both, 2: both, 3: one}, MONDAY, RIGA)
    assert grid[18 - FIRST_HOUR][0] == 3
    assert grid[19 - FIRST_HOUR][0] == 2
    assert grid[20 - FIRST_HOUR][0] == 0


def test_heatmap_ignores_partially_free_hours():
    grid = build_heatmap({1: [(utc(7, 16), utc(7, 16, 30))]}, MONDAY, RIGA)
    assert grid[18 - FIRST_HOUR][0] == 0


def test_to_rows_builds_labels_and_percentages():
    rows = to_rows([[1.0, 0.5]], scale=1)
    assert rows[0]["label"] == "06:00"
    assert [cell["percent"] for cell in rows[0]["cells"]] == [100, 50]


def test_to_rows_scales_by_member_count_and_handles_zero():
    assert to_rows([[2, 0]], scale=4)[0]["cells"][0]["percent"] == 50
    assert to_rows([[2, 0]], scale=0)[0]["cells"][0]["percent"] == 0