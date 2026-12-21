"""平日5日分の労働時間を元にして、1週間の合計労働時間を求める。"""

week_hours = [8, 9, 7, 10, 8]
total = 0

for hours in week_hours:
    total = total + hours
    print(f"{hours} 時間（ここまでの合計 {total} 時間）")

print(f"1週間の合計は {total} 時間")
