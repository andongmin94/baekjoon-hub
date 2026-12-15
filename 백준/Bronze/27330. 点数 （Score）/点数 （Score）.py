N = int(input())
A = list(map(int, input().split()))
M = int(input())
B = list(map(int, input().split()))

sum = 0
for i in range(N):
    sum += A[i];
    for j in range(M):
        if (sum == B[j]):
            sum = 0

print(sum)