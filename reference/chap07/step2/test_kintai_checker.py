"""勤怠チェッカーの関数の単体テスト。

使い方：python3 -m pytest tests -q
"""

import pytest

from app.kintai_checker import (
    calculate_overtime,
    check_row,
    find_problems,
    format_minutes,
    parse_time,
    summarize_overtime,
)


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


# ---- check_row：表示する値のリストと残業時間の組を返す ----

def make_row(start, end, break_minutes):
    """テスト用の1行分のデータを作る。"""
    return {
        "date": "2026-12-01", "employee_id": "E001", "name": "山田 太郎",
        "start": start, "end": end, "break_minutes": break_minutes,
    }


def test_check_row_returns_zero_without_overtime():
    assert check_row(make_row("09:00", "17:00", "60"), set()) == (None, 0)


def test_check_row_returns_overtime():
    result, overtime = check_row(make_row("09:00", "20:00", "60"), set())
    assert result == ["2026-12-01", "E001", "山田 太郎", "10時間0分", "8時間を超える労働"]
    assert overtime == 120


def test_check_row_returns_zero_when_work_is_zero():
    assert check_row(make_row("09:00", "10:00", "60"), set()) == (None, 0)


def test_check_row_returns_none_when_punch_is_missing():
    result, overtime = check_row(make_row("09:00", "", "60"), set())
    assert result == ["2026-12-01", "E001", "山田 太郎", "計算できません", "打刻漏れ"]
    assert overtime is None


def test_check_row_returns_none_when_break_is_too_long():
    result, overtime = check_row(make_row("09:00", "10:00", "90"), set())
    assert result == ["2026-12-01", "E001", "山田 太郎", "計算できません", "エラー（休憩時間が勤務時間より長いです）"]
    assert overtime is None


# ---- summarize_overtime：社員ごとに残業時間を集計する ----
# 集計に使う列だけを含む行を用意して、残業時間（分）のリストと一緒に渡す

YAMADA = {"employee_id": "E001", "name": "山田 太郎"}
SATO = {"employee_id": "E002", "name": "佐藤 花子"}


def test_summarize_overtime_adds_up_for_each_employee():
    assert summarize_overtime([SATO, YAMADA, SATO], [30, 60, 15]) == [
        ["E002", "佐藤 花子", "0時間45分", "0", ""],
        ["E001", "山田 太郎", "1時間0分", "0", ""],
    ]


def test_summarize_overtime_includes_employee_without_overtime():
    assert summarize_overtime([YAMADA], [0]) == [["E001", "山田 太郎", "0時間0分", "0", ""]]


def test_summarize_overtime_counts_excluded_rows():
    assert summarize_overtime([YAMADA, YAMADA, YAMADA], [None, 60, None]) == [
        ["E001", "山田 太郎", "1時間0分", "2", ""],
    ]


def test_summarize_overtime_ignores_empty_employee_id():
    no_id = {"employee_id": "", "name": "山田 太郎"}
    assert summarize_overtime([no_id, SATO], [None, 60]) == [["E002", "佐藤 花子", "1時間0分", "0", ""]]
    assert summarize_overtime([no_id], [None]) == []


def test_summarize_overtime_uses_last_name():
    renamed = {"employee_id": "E001", "name": "鈴木 太郎"}
    assert summarize_overtime([YAMADA, renamed], [60, 60]) == [["E001", "鈴木 太郎", "2時間0分", "0", ""]]


def test_no_warning_at_45_hours():
    assert summarize_overtime([YAMADA], [45 * 60]) == [["E001", "山田 太郎", "45時間0分", "0", ""]]


def test_warning_over_45_hours():
    assert summarize_overtime([YAMADA, YAMADA], [45 * 60 + 1, None]) == [
        ["E001", "山田 太郎", "45時間1分", "1", "45時間を超える残業"],
    ]
