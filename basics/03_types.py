a = "9"
b = "1"
print(a + b)
print(int(a) + int(b))

start = "09:30"
hour_text, minute_text = start.split(":")
minutes = int(hour_text) * 60 + int(minute_text)
print(f"{start} は 0時から {minutes} 分後")
