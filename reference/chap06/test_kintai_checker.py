"""勤怠チェッカーの関数の単体テスト。

使い方：python3 -m pytest tests -q
"""

import pytest

from app.kintai_checker import calculate_overtime, find_problems, format_minutes, parse_time


# ---- parse_time：時刻を「0時からの分数」に変換する ----

def test_parse_time_converts_to_minutes():
    assert parse_time("09:30", "始業時刻") == 570


def test_parse_time_accepts_first_and_last_time():
    assert parse_time("00:00", "始業時刻") == 0
    assert parse_time("23:59", "終業時刻") == 1439


def test_parse_time_returns_none_when_empty():
    assert parse_time("", "始業時刻") is None


def test_parse_time_rejects_invalid_hour():
    with pytest.raises(ValueError, match="始業時刻が不正です：25:00"):
        parse_time("25:00", "始業時刻")


def test_parse_time_rejects_invalid_minute():
    with pytest.raises(ValueError, match="終業時刻が不正です：18:60"):
        parse_time("18:60", "終業時刻")


def test_parse_time_rejects_text():
    with pytest.raises(ValueError, match="始業時刻が不正です：九時"):
        parse_time("九時", "始業時刻")


# ---- format_minutes：分数を「◯時間◯分」の形にする ----

def test_format_minutes():
    assert format_minutes(481) == "8時間1分"


def test_format_minutes_keeps_zero():
    assert format_minutes(480) == "8時間0分"
    assert format_minutes(0) == "0時間0分"


# ---- find_problems：該当する条件を調べる ----
# 時刻は「0時からの分数」で渡す（例：9 * 60 は 9:00、17 * 60 + 45 は 17:45）

# 6時間の境界値（6時間 = 360分）
def test_six_hours_needs_no_break():
    assert find_problems(start=9 * 60, end=15 * 60, break_minutes=0, work_minutes=360) == []


def test_over_six_hours_with_44_minutes_break():
    assert find_problems(start=9 * 60, end=15 * 60 + 45, break_minutes=44, work_minutes=361) == ["休憩不足"]


def test_over_six_hours_with_45_minutes_break():
    assert find_problems(start=9 * 60, end=15 * 60 + 46, break_minutes=45, work_minutes=361) == []


# 8時間の境界値（8時間 = 480分）
def test_eight_hours_with_45_minutes_break():
    assert find_problems(start=9 * 60, end=17 * 60 + 45, break_minutes=45, work_minutes=480) == []


def test_over_eight_hours_with_60_minutes_break():
    assert find_problems(start=9 * 60, end=18 * 60 + 1, break_minutes=60, work_minutes=481) == ["8時間を超える労働"]


def test_over_eight_hours_with_59_minutes_break():
    assert find_problems(start=9 * 60, end=18 * 60, break_minutes=59, work_minutes=481) == ["休憩不足", "8時間を超える労働"]


# 深夜の時間帯の境界値（22時と5時）
def test_end_at_22_is_not_night():
    assert find_problems(start=14 * 60, end=22 * 60, break_minutes=60, work_minutes=420) == []


def test_end_after_22_is_night():
    assert find_problems(start=14 * 60, end=22 * 60 + 1, break_minutes=60, work_minutes=421) == ["深夜の勤務"]


def test_start_at_5_is_not_night():
    assert find_problems(start=5 * 60, end=13 * 60, break_minutes=60, work_minutes=420) == []


def test_start_before_5_is_night():
    assert find_problems(start=4 * 60 + 59, end=13 * 60, break_minutes=60, work_minutes=421) == ["深夜の勤務"]


# 3つの条件すべてに該当する
def test_all_problems_in_order():
    assert find_problems(start=13 * 60, end=22 * 60 + 30, break_minutes=45, work_minutes=525) == ["休憩不足", "8時間を超える労働", "深夜の勤務"]


# ---- calculate_overtime：1日の残業時間を計算する ----

def test_overtime_is_zero_when_no_work():
    assert calculate_overtime(0) == 0


def test_overtime_is_zero_under_eight_hours():
    assert calculate_overtime(420) == 0


def test_overtime_is_zero_at_eight_hours():
    assert calculate_overtime(480) == 0


def test_overtime_is_one_minute_over_eight_hours():
    assert calculate_overtime(481) == 1


def test_overtime_for_long_work():
    assert calculate_overtime(690) == 210
