for _ in range(int(input())):
    n, m, l = map(int, input().split())
    s = list(map(int, input().split()))

    ans = l
    for x in s:
        if x != -1:
            ans = max(ans, m - x)

    if ans == 1:
        print("The scoreboard has been frozen with 1 minute remaining.")
    else:
        print(f"The scoreboard has been frozen with {ans} minutes remaining.")
