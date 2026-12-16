s = input().strip()

vowels = []
for i in range(len(s)):
    if s[i] in 'aeiou':
        vowels.append(i + 1)
        
if s[-1] in 'aeiouns':
    if len(vowels) >= 2:
        print(vowels[-2])
    else:
        print(-1)
else:
    if len(vowels) >= 1:
        print(vowels[-1])
    else:
        print(-1)