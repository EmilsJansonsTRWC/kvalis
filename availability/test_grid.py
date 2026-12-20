from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from availability.grid import (
    ROWS,
    build_heatmap,
    build_paint_rows,
    build_week_grid,
    cell_bounds,
    cells_to_intervals,
    cells_to_rules,
    intervals_to_cells,
    monday_of,
    overlap_fraction,
    parse_cells,
    parse_week,
    past_cells,
    row_label,
    rules_to_cells,
    to_rows,
    week_window,
)

RIGA = ZoneInfo("Europe/Riga")
UTC = timezone.utc
MONDAY = date(2030, 1, 7)  # 7 January 2030 is a Monday


def utc(day, hour, minute=0):
    return datetime(2030, 1, day, hour, minute, tzinfo=UTC)


def test_monday_of_midweek_day():
    assert monday_of(date(2030, 1, 10)) == MONDAY


def test_monday_of_monday_is_itself():
    assert monday_of(MONDAY) == MONDAY


def test_parse_week_valid_date():
    assert parse_week("2030-01-10", date(2030, 1, 16)) == MONDAY


def test_parse_week_invalid_or_missing_uses_current_week():
    assert parse_week("abc", date(2030, 1, 16)) == date(2030, 1, 14)
    assert parse_week(None, date(2030, 1, 16)) == date(2030, 1, 14)


def test_week_window_covers_seven_days():
    assert week_window(MONDAY, RIGA) == (utc(6, 22), utc(13, 22))


def test_overlap_fraction():
    interval = [(utc(7, 9), utc(7, 9, 30))]
    assert overlap_fraction(interval, utc(7, 9), utc(7, 10)) == 0.5
    assert overlap_fraction([(utc(7, 8), utc(7, 11))], utc(7, 9), utc(7, 10)) == 1.0
    assert overlap_fraction([(utc(7, 12), utc(7, 13))], utc(7, 9), utc(7, 10)) == 0.0


def test_overlap_fraction_handles_other_timezones():
    interval = (datetime(2030, 1, 7, 11, tzinfo=RIGA), datetime(2030, 1, 7, 12, tzinfo=RIGA))
    assert overlap_fraction([interval], utc(7, 9), utc(7, 10)) == 1.0


def test_row_label():
    assert row_label(0) == "00:00" and row_label(1) == "00:30" and row_label(36) == "18:00"
    assert row_label(47) == "23:30"


def test_cell_bounds_half_hour_in_utc():
    assert cell_bounds(MONDAY, 18, RIGA) == (utc(7, 7), utc(7, 7, 30))


def test_last_row_ends_at_midnight():
    assert cell_bounds(MONDAY, 47, RIGA) == (utc(7, 21, 30), utc(7, 22))


def test_cell_bounds_respects_daylight_saving_time():
    start, end = cell_bounds(date(2030, 3, 31), 24, RIGA)
    assert start == datetime(2030, 3, 31, 9, tzinfo=UTC)
    assert end == datetime(2030, 3, 31, 9, 30, tzinfo=UTC)


def test_week_grid_marks_free_cells():
    grid = build_week_grid([(utc(7, 16), utc(7, 18))], MONDAY, RIGA)
    assert len(grid) == ROWS and all(len(row) == 7 for row in grid)
    assert [grid[r][0] for r in (36, 37, 38, 39)] == [1.0] * 4
    assert grid[40][0] == 0.0 and grid[36][1] == 0.0


def test_partial_cell_is_not_a_full_cell():
    assert intervals_to_cells([(utc(7, 16), utc(7, 16, 15))], MONDAY, RIGA) == set()


def test_cells_round_trip():
    cells = {(0, 36), (0, 37), (0, 38), (2, 10)}
    intervals = cells_to_intervals(cells, MONDAY, RIGA)
    assert len(intervals) == 2
    assert intervals_to_cells(intervals, MONDAY, RIGA) == cells


def test_adjacent_cells_merge_into_one_interval():
    assert cells_to_intervals({(0, 36), (0, 37)}, MONDAY, RIGA) == [(utc(7, 16), utc(7, 17))]


def test_heatmap_counts_users_free_for_the_whole_cell():
    both = [(utc(7, 16), utc(7, 18))]
    one = [(utc(7, 16), utc(7, 17))]
    grid = build_heatmap({1: both, 2: both, 3: one}, MONDAY, RIGA)
    assert grid[36][0] == 3 and grid[37][0] == 3
    assert grid[38][0] == 2 and grid[39][0] == 2 and grid[40][0] == 0


def test_heatmap_ignores_partially_free_cells():
    grid = build_heatmap({1: [(utc(7, 16), utc(7, 16, 15))]}, MONDAY, RIGA)
    assert grid[36][0] == 0


def test_to_rows_labels_and_percent():
    rows = to_rows([[1, 0], [2, 4]], scale=4)
    assert rows[0]["label"] == "00:00" and rows[0]["show_label"] is True
    assert rows[1]["show_label"] is False
    assert [cell["percent"] for cell in rows[1]["cells"]] == [50, 100]
    assert to_rows([[2]], scale=0)[0]["cells"][0]["percent"] == 0


def test_past_cells():
    past = past_cells(MONDAY, RIGA, utc(7, 7, 45))  # inside 09:30-10:00 Riga (row 19)
    assert (0, 18) in past and (0, 19) not in past
    assert (1, 0) not in past and (0, 0) in past


def test_parse_cells_ignores_garbage():
    assert parse_cells("0:36, 1:2,9:5,3:99,x:1,,2") == {(0, 36), (1, 2)}
    assert parse_cells(None) == set() and parse_cells("") == set()


def test_cells_to_rules_merges_consecutive_rows():
    rules = cells_to_rules({(1, 36), (1, 37), (1, 38), (1, 40)})
    assert rules == [(1, time(18), time(19, 30)), (1, time(20), time(20, 30))]


def test_rule_reaching_the_end_of_the_day_ends_at_midnight():
    assert cells_to_rules({(4, 46), (4, 47)}) == [(4, time(23), time(0))]


def test_whole_day_rule():
    cells = {(0, r) for r in range(ROWS)}
    rules = cells_to_rules(cells)
    assert rules == [(0, time(0), time(0))]
    assert rules_to_cells(rules) == cells


def test_rules_round_trip():
    cells = {(0, 2), (0, 3), (6, 40), (6, 47)}
    assert rules_to_cells(cells_to_rules(cells)) == cells


def test_paint_rows_states():
    rows = build_paint_rows(on={(0, 1)}, locked={(1, 1)}, past={(2, 1), (1, 0), (0, 0)})
    states = {(c["day"], c["row"]): c["state"] for r in rows for c in r["cells"]}
    assert states[(0, 1)] == "on" and states[(1, 1)] == "locked"
    assert states[(2, 1)] == "past" and states[(0, 5)] == "off"
    assert len(rows) == ROWS and rows[0]["show_label"] and not rows[1]["show_label"]


def test_free_past_cells_are_marked_past_on():
    rows = build_paint_rows(on={(0, 0)}, locked={(1, 0)}, past={(0, 0), (1, 0)})
    states = {(c["day"], c["row"]): c["state"] for r in rows for c in r["cells"]}
    assert states[(0, 0)] == "past-on" and states[(1, 0)] == "past-on"