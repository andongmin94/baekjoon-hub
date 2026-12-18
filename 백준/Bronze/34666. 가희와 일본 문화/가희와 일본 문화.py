for _ in range(int(input())):
    a, b, c, d = map(int, input().split())

    cond1 = (a in (1, 2))
    cond2 = (d >= 50)
    cut = 100 if a == 1 else 90
    cond3_1 = (b * 3 < cut) and (c * 3 < cut)
    cond3_2 = (b <= 21) or (c <= 21)

    if cond1 and cond2 and (cond3_1 or cond3_2):
        print("YES")
    else:
        print("NO")