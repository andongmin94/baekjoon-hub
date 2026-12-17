a = int(input())
b = list(input())

for i in range(a):
    if i != 0:
        if b[i] == b[i-1]:
           b[i] = b[i].upper()
           b[i-1] = b[i-1].upper()
print("".join(b))