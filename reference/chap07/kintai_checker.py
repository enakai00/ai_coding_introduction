"""勤怠チェッカー：勤怠データのCSVファイルを読み、確認が必要な日と、社員ごとの残業時間の合計を表示する。

使い方：python3 app/kintai_checker.py 勤怠ファイルのパス
"""

import csv
import io
import sys
from collections import Counter
from datetime import date, datetime

# 入力ファイルに必要な列
COLUMNS = ["date", "employee_id", "name", "start", "end", "break_minutes"]

# 出力結果のヘッダー
OUTPUT_HEADER = ["date", "employee_id", "name", "work_time", "problems"]
SUMMARY_HEADER = ["employee_id", "name", "overtime", "excluded_rows", "warning"]

# 勤怠のルール（時刻と時間は、すべて「分」で表す）
SIX_HOURS = 6 * 60
EIGHT_HOURS = 8 * 60
BREAK_OVER_SIX_HOURS = 45    # 労働時間が6時間を超える場合に必要な休憩
BREAK_OVER_EIGHT_HOURS = 60  # 労働時間が8時間を超える場合に必要な休憩
NIGHT_END = 5 * 60           # 深夜の時間帯の終わり（5時）
NIGHT_START = 22 * 60        # 深夜の時間帯の始まり（22時）
OVERTIME_LIMIT = 45 * 60     # 1か月の残業時間の上限の目安（45時間）

CANNOT_CALCULATE = "計算できません"


def read_rows(path: str) -> list[dict[str, str]]:
    """CSVファイルを読み込み、行のリストを返す。"""
    # utf-8-sig を指定すると、先頭に目印（BOM）が付いたUTF-8のファイルも読める
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        header = reader.fieldnames or []
        missing = [column for column in COLUMNS if column not in header]
        if header and missing:
            raise ValueError(f"必要な列がありません：{'、'.join(missing)}")

        rows = []
        for data in reader:
            # 必要な列だけを取り出し、前後の余分な空白を取り除く
            rows.append({column: (data[column] or "").strip() for column in COLUMNS})
        return rows


def check_date(text: str) -> date:
    """実在する日付か確かめ、変換した日付を返す。正しくなければ ValueError を発生させる。"""
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"日付が不正です：{text}") from None


def find_duplicates(rows: list[dict[str, str]]) -> set[tuple[date, str]]:
    """2行以上ある「日付と社員番号の組」の集合を返す。"""
    counts = Counter()
    for row in rows:
        # 社員番号が空欄の行と、日付が不正な行は、重複の対象にしない
        if row["employee_id"] == "":
            continue
        try:
            work_date = check_date(row["date"])
        except ValueError:
            continue
        counts[(work_date, row["employee_id"])] += 1
    return {key for key, count in counts.items() if count > 1}


def is_number(text: str) -> bool:
    """半角数字だけの文字列なら True を返す。"""
    return text.isascii() and text.isdigit()


def parse_time(text: str, label: str) -> int | None:
    """時刻を「0時からの分数」に変換する（例："09:30" → 570）。空なら None を返す。"""
    if text == "":
        return None

    parts = text.split(":")
    if len(parts) == 2 and is_number(parts[0]) and is_number(parts[1]):
        hour = int(parts[0])
        minute = int(parts[1])
        if hour <= 23 and minute <= 59:
            return hour * 60 + minute
    raise ValueError(f"{label}が不正です：{text}")


def parse_break(text: str) -> int | None:
    """休憩時間を数値に変換する（例："60" → 60）。空なら None を返す。"""
    if text == "":
        return None
    if is_number(text):
        return int(text)
    raise ValueError(f"休憩時間が不正です：{text}")


def find_problems(start: int, end: int, break_minutes: int, work_minutes: int) -> list[str]:
    """休憩不足、8時間を超える労働、深夜の勤務のうち、該当する条件のリストを返す。"""
    problems = []

    if work_minutes > EIGHT_HOURS:
        required_break = BREAK_OVER_EIGHT_HOURS
    elif work_minutes > SIX_HOURS:
        required_break = BREAK_OVER_SIX_HOURS
    else:
        required_break = 0

    if break_minutes < required_break:
        problems.append("休憩不足")
    if work_minutes > EIGHT_HOURS:
        problems.append("8時間を超える労働")
    if start < NIGHT_END or end > NIGHT_START:
        problems.append("深夜の勤務")

    return problems


def calculate_overtime(work_minutes: int) -> int:
    """1日の労働時間（分）のうち、8時間を超えた分を返す。8時間以下なら0を返す。"""
    if work_minutes > EIGHT_HOURS:
        return work_minutes - EIGHT_HOURS
    return 0


def sum_overtime(records: list[tuple[str, str, int | None]]) -> dict[str, dict[str, str | int]]:
    """社員ごとに、残業時間の合計（分）と、合計に含めなかった行の数を集計する。

    records には、1行ごとの「社員番号、氏名、残業時間（分）」の組を渡す。
    残業時間は、計算できない行では None とする。
    """
    summary = {}
    for employee_id, name, overtime in records:
        # 社員番号が空欄の行は、誰の勤務かがわからないので、集計しない
        if employee_id == "":
            continue

        # はじめて現れた社員は、0から数え始める
        if employee_id not in summary:
            summary[employee_id] = {"name": name, "overtime": 0, "excluded_rows": 0}

        # 氏名が違う場合は、最後に現れた行の氏名を使う
        summary[employee_id]["name"] = name

        if overtime is None:
            summary[employee_id]["excluded_rows"] += 1
        else:
            summary[employee_id]["overtime"] += overtime
    return summary


def check_overtime_limit(overtime: int) -> str:
    """残業時間の合計（分）が45時間を超える場合は警告を返す。45時間以下なら空の文字列を返す。"""
    if overtime > OVERTIME_LIMIT:
        return "45時間を超える残業"
    return ""


def format_minutes(minutes: int) -> str:
    """分数を読みやすい形に変換する（例：481 → "8時間1分"）。"""
    return f"{minutes // 60}時間{minutes % 60}分"


def to_csv_line(values: list[str]) -> str:
    """値のリストを「,」区切りの1行の文字列に変換する。"""
    # csv.writer を使うと、「,」を含む値が自動で " に囲まれる
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="").writerow(values)
    return buffer.getvalue()


def check_row(row: dict[str, str], duplicates: set[tuple[date, str]]) -> tuple[list[str] | None, int | None]:
    """1行分のデータを調べ、「表示する値のリスト」と「残業時間（分）」の組を返す。

    表示する値のリストは、該当する条件がなければ None になる。
    残業時間は、労働時間を計算できない行（打刻漏れ、入力漏れ、エラー）では None になる。

    duplicates には、find_duplicates で見つけた、重複している日付と社員番号の組を渡す。
    """
    work_text = CANNOT_CALCULATE
    overtime = None
    problems = []

    try:
        # 社員番号が空欄の行は、誰の勤務かがわからないので、ほかの条件を調べない
        if row["employee_id"] == "":
            raise ValueError("社員番号が空欄です")

        # 重複した行は、どの行が正しいかがわからないので、ほかの条件を調べない
        work_date = check_date(row["date"])
        if (work_date, row["employee_id"]) in duplicates:
            raise ValueError("同じ日付、同じ社員番号の行が複数あります")

        # 文字を数値に変換する（不正な値があれば、下の except に進む）
        start = parse_time(row["start"], "始業時刻")
        end = parse_time(row["end"], "終業時刻")
        break_minutes = parse_break(row["break_minutes"])

        # 空欄を調べる
        if start is None or end is None:
            problems.append("打刻漏れ")
        if break_minutes is None:
            problems.append("入力漏れ")

        # 空欄がなければ、労働時間を計算して残りの条件を調べる
        if not problems:
            if end < start:
                raise ValueError("終業時刻が始業時刻より前です")
            work_minutes = end - start - break_minutes
            if work_minutes < 0:
                raise ValueError("休憩時間が勤務時間より長いです")
            work_text = format_minutes(work_minutes)
            overtime = calculate_overtime(work_minutes)
            problems = find_problems(start, end, break_minutes, work_minutes)
    except ValueError as error:
        problems = [f"エラー（{error}）"]

    if not problems:
        return None, overtime
    return [row["date"], row["employee_id"], row["name"], work_text, "／".join(problems)], overtime


def print_summary(summary: dict[str, dict[str, str | int]]) -> None:
    """社員ごとの残業時間の合計を表示する。集計の結果が空の場合は、何も表示しない。"""
    if not summary:
        return

    print()  # 一覧との間を1行空ける
    print(to_csv_line(SUMMARY_HEADER))
    for employee_id, data in summary.items():
        overtime_text = format_minutes(data["overtime"])
        warning = check_overtime_limit(data["overtime"])
        print(to_csv_line([employee_id, data["name"], overtime_text, str(data["excluded_rows"]), warning]))


def main() -> None:
    """全体の進行役：ファイルを読み込み、1行ずつ調べて結果を表示する。"""
    if len(sys.argv) != 2:
        print("使い方：python3 app/kintai_checker.py 勤怠ファイルのパス")
        sys.exit(1)
    path = sys.argv[1]

    try:
        rows = read_rows(path)
    except FileNotFoundError:
        print(f"ファイルが見つかりません：{path}")
        sys.exit(1)
    except UnicodeDecodeError:
        print(f"ファイルの文字コードがUTF-8ではありません：{path}")
        sys.exit(1)
    except ValueError as error:
        print(error)
        sys.exit(1)

    if not rows:
        print("データがありません")
        return

    duplicates = find_duplicates(rows)
    results = []
    records = []
    for row in rows:
        result, overtime = check_row(row, duplicates)
        if result is not None:
            results.append(result)
        records.append((row["employee_id"], row["name"], overtime))

    if results:
        print(to_csv_line(OUTPUT_HEADER))
        for result in results:
            print(to_csv_line(result))
    else:
        print("該当するデータはありません")

    print_summary(sum_overtime(records))


if __name__ == "__main__":
    main()
