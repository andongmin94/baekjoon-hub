m = int(input())
n = int(input())

is_prime = [True] * (n + 1)
is_prime[0] = False
if n >= 1:
    is_prime[1] = False

for i in range(2, int(n ** 0.5) + 1):
    if is_prime[i]:
        for j in range(i * i, n + 1, i):
            is_prime[j] = False

primes = [x for x in range(m, n + 1) if is_prime[x]]

if primes:
    print(sum(primes))
    print(primes[0])
else:
    print(-1)
