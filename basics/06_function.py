def overtime(work_hours):
    if work_hours > 8:
        return work_hours - 8
    return 0


print(overtime(10))
print(overtime(8))
print(overtime(6))
