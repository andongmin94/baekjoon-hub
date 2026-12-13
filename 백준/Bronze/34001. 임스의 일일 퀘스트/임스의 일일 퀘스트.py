L = int(input())

arcane = [
    (200, 210, 220),
    (210, 220, 225),
    (220, 225, 230),
    (225, 230, 235),
    (230, 235, 245),
    (235, 245, 250)
]

grandis = [
    (260, 265, 270),
    (265, 270, 275),
    (270, 275, 280),
    (275, 280, 285),
    (280, 285, 290),
    (285, 290, 295),
    (290, 295, 300)
]

def quest(a, b, c):
    if L < a:
        return 0
    elif L < b:
        return 500
    elif L < c:
        return 300
    else:
        return 100

print(*(quest(a, b, c) for a, b, c in arcane))
print(*(quest(a, b, c) for a, b, c in grandis))