n, m = map(int, input().split())
arr = [] * m
arr = list(map(int, input().split()))
for _ in range(n):
    a, b, c = map(int, input().split())
    if (arr[a-1] > 0):
        arr[a-1] -= 1
        print(a, end=" ")
    elif (arr[b-1] > 0):
        arr[b-1] -= 1
        print(b, end=" ")
    elif (arr[c-1] > 0):
        arr[c-1] -= 1
        print(c, end=" ")
    else:
        print(-1)