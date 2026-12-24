n, m = map(int, input().split())
arr = [list(map(int, input().split())) for _ in range(n)]

min_dist = 10000
a, b = -1, -1
center = (m + 1) // 2

for i in range(n):
    for j in range(m):
        if arr[i][j] == 0:
            r = i + 1
            c = j + 1
            dis = r + abs(center - c)
            if dis < min_dist:
                min_dist = dis
                a, b = r, c

if a == -1:
    print(-1)
else:
    print(a, b)
