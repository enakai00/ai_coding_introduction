"""山田さんの出社時刻・退社時刻・休憩時間から、その日の労働時間を求めて表示する。"""

name = "山田"
start_hour = 9
end_hour = 18
break_hours = 1

work_hours = end_hour - start_hour - break_hours
print(f"{name}さんの労働時間は {work_hours} 時間です")
