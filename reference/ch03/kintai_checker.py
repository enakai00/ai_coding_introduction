"""勤怠チェッカー（第3章の基準コード）

勤怠CSVを読み込み、1日ごとの労働時間を計算して、気になる点を警告します。
使い方: python kintai_checker.py ../../data/attendance_2026-11.csv
"""

import csv
import sys

# 本書で使うルール（学習用に単純化しています。実際の判断は社内規則と担当者に確認してください）
DAILY_LIMIT_MINUTES = 8 * 60       # 1日の法定労働時間: 8時間
BREAK_RULE_6H_MINUTES = 45         # 6時間を超えたら休憩45分以上
BREAK_RULE_8H_MINUTES = 60         # 8時間を超えたら休憩60分以上
LATE_NIGHT_START_MINUTES = 22 * 60  # 深夜帯の始まり: 22:00


def to_minutes(time_text):
    """"09:30" のような時刻の文字列を、0時からの分数（570）に変換する。"""
    hours, minutes = time_text.split(":")
    return int(hours) * 60 + int(minutes)


def format_minutes(total_minutes):
    """分数（510）を "8:30" のような表記に変換する。"""
    return f"{total_minutes // 60}:{total_minutes % 60:02d}"


def check_day(row):
    """1日分の記録を調べ、労働時間（分）と警告のリストを返す。"""
    warnings = []

    if row["start"] == "" or row["end"] == "":
        warnings.append("打刻漏れ")
        return None, warnings

    start = to_minutes(row["start"])
    end = to_minutes(row["end"])
    break_minutes = int(row["break_minutes"])

    if end <= start:
        warnings.append("終業が始業より前（日をまたいだ勤務？要確認）")
        return None, warnings

    work_minutes = end - start - break_minutes

    if work_minutes > 8 * 60 and break_minutes < BREAK_RULE_8H_MINUTES:
        warnings.append("休憩不足（8時間超は60分以上）")
    elif work_minutes > 6 * 60 and break_minutes < BREAK_RULE_6H_MINUTES:
        warnings.append("休憩不足（6時間超は45分以上）")

    if work_minutes > DAILY_LIMIT_MINUTES:
        overtime = work_minutes - DAILY_LIMIT_MINUTES
        warnings.append(f"時間外労働 {format_minutes(overtime)}")

    if end > LATE_NIGHT_START_MINUTES:
        warnings.append("深夜帯（22時以降）の勤務あり")

    return work_minutes, warnings


def main():
    if len(sys.argv) != 2:
        print("使い方: python kintai_checker.py 勤怠CSVのパス")
        sys.exit(1)

    csv_path = sys.argv[1]
    warning_count = 0

    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            work_minutes, warnings = check_day(row)
            if not warnings:
                continue
            warning_count += 1
            work_text = format_minutes(work_minutes) if work_minutes is not None else "-"
            print(f"{row['date']}  {row['name']}  労働 {work_text}  " + " / ".join(warnings))

    print(f"\n警告のある日: {warning_count} 件")


if __name__ == "__main__":
    main()
