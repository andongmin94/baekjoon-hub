h1,m1,s1 = map(int, input().split(':'))
h2,m2,s2 = map(int, input().split(':'))
q=h1*3600+m1*60+s1
w=h2*3600+m2*60+s2
a, b = map(int, input().split(" "))

if a * ((100 - b) / 100) <= w - q:
    print(1)
else:
    print(0)