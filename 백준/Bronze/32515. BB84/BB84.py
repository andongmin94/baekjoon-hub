N = int(input())

a = input()
b = input()
c = input()
d = input()

key = []

for i in range(N):
    if a[i] == c[i]:
        if b[i] != d[i]:
            print("htg!")
            break
        key.append(b[i])
else:
    print("".join(key))