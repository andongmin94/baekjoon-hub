for _ in range(int(input())):
    n, s = map(int, input().split())
    if s == 10000000 + n:
        print("Yes")
    else:
        print("No")
