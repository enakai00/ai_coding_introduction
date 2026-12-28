"""1日の労働時間のうち、8時間を超えた分を残業時間として求める。"""

def overtime(work_hours: int) -> int:
    if work_hours > 8:
        return work_hours - 8
    return 0


print(overtime(10))
print(overtime(8))
print(overtime(6))
