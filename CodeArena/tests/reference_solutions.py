"""Trusted, straightforward reference functions used to verify seed outputs."""
from collections import Counter, deque
import heapq
import math

def solve(number, raw):
    lines=raw.splitlines()
    if number==1:
        a,b=map(int,raw.split());return str(a+b)
    if number==2:
        return 'Even' if int(raw)%2==0 else 'Odd'
    if number==3:
        return str(max(map(int,raw.split())))
    if number==4:
        n=int(raw);return '\n'.join(str(n*i) for i in range(1,11))
    if number==5:
        n=int(raw);return str(n*(n+1)//2)
    if number==6:
        return str(math.factorial(int(raw)))
    if number==7:
        n=int(raw);prime=n>=2 and all(n%i for i in range(2,math.isqrt(n)+1));return 'Prime' if prime else 'Not Prime'
    if number==8:
        n=int(raw);return str((-1 if n<0 else 1)*int(str(abs(n))[::-1]))
    if number==9:
        n=int(raw);return 'Yes' if n>=0 and str(n)==str(n)[::-1] else 'No'
    if number==10:
        n=int(raw);digits=str(n);return 'Yes' if sum(int(d)**len(digits) for d in digits)==n else 'No'
    if number==11:
        n=int(raw);a,b=0,1;out=[]
        for _ in range(n):out.append(str(a));a,b=b,a+b
        return ' '.join(out)
    if number==12:
        a,b=map(int,raw.split());g=math.gcd(a,b);return f'{g} {abs(a*b)//g if g else 0}'
    if number in (13,14,15,18,19,20,22,24):
        first=lines[0].split()
        if number==13:
            vals=list(map(int,lines[1].split()));unique=sorted(set(vals),reverse=True);return str(unique[1] if len(unique)>1 else -1)
        if number==14:
            vals=list(map(int,lines[1].split()));return ' '.join(map(str,dict.fromkeys(vals)))
        if number==15:
            vals=list(map(int,lines[1].split()));ordered=[x for x in vals if x!=0]+[0]*vals.count(0);return ' '.join(map(str,ordered))
        if number==18:
            n=int(first[0]);vals=list(map(int,lines[1].split()));return str(n*(n+1)//2-sum(vals))
        if number==19:
            vals=list(map(int,lines[1].split()));target=int(lines[2]);
            try:return str(vals.index(target))
            except ValueError:return '-1'
        if number==20:
            vals=list(map(int,lines[1].split()));target=int(lines[2]);seen={}
            for j,v in enumerate(vals):
                if target-v in seen:return f'{seen[target-v]} {j}'
                seen[v]=j
            return '-1'
        if number==22:
            n,m=map(int,first);a=list(map(int,lines[1].split())) if n else [];b=list(map(int,lines[2].split())) if m else [];return ' '.join(map(str,sorted(a+b)))
        if number==24:
            n=int(first[0]);vals=list(map(int,lines[1].split())) if n else [];return ' '.join(map(str,sorted(vals)))
    if number==16:
        return 'Yes' if Counter(lines[0])==Counter(lines[1]) else 'No'
    if number==17:
        text=raw.rstrip('\n');counts=Counter(text);return next((c for c in text if counts[c]==1),'-1')
    if number==21:
        stack=[];pairs={')':'(',']':'[','}':'{'};valid=True
        for c in raw.strip():
            if c in '([{':stack.append(c)
            elif c in pairs:
                if not stack or stack.pop()!=pairs[c]:valid=False;break
        return str(valid and not stack)
    if number==23:
        n=int(lines[0]);words=lines[1:1+n];prefix=words[0]
        for word in words[1:]:
            while not word.startswith(prefix):prefix=prefix[:-1]
        return prefix or '-1'
    if number==25:
        text=raw.rstrip('\n');start=best=0;last={}
        for i,c in enumerate(text):
            if c in last and last[c]>=start:start=last[c]+1
            last[c]=i;best=max(best,i-start+1)
        return str(best)
    if number==26:
        tokens=lines[0].split();values=[None if x.lower()=='null' else int(x) for x in tokens];orders=[[],[],[]]
        def visit(i):
            if i>=len(values) or values[i] is None:return
            orders[0].append(str(values[i]));visit(2*i+1);orders[1].append(str(values[i]));visit(2*i+2);orders[2].append(str(values[i]))
        visit(0);return '\n'.join(' '.join(x) for x in orders)
    if number==27:
        tokens=lines[0].split();target=int(lines[1]);return 'Found' if str(target) in tokens else 'Not Found'
    if number==28:
        n,m=map(int,lines[0].split());graph=[[] for _ in range(n)]
        for i in range(1,m+1):
            a,b=map(int,lines[i].split());graph[a].append(b);graph[b].append(a)
        source=int(lines[m+1]);seen={source};q=deque([source]);out=[]
        while q:
            u=q.popleft();out.append(str(u))
            for v in sorted(graph[u]):
                if v not in seen:seen.add(v);q.append(v)
        return ' '.join(out)
    if number==29:
        n=int(raw);a,b=1,1
        for _ in range(n):a,b=b,a+b
        return str(a)
    if number==30:
        n,m=map(int,lines[0].split());graph=[[] for _ in range(n)]
        for i in range(1,m+1):
            a,b,w=map(int,lines[i].split());graph[a].append((b,w))
        source=int(lines[m+1]);d=[math.inf]*n;d[source]=0;q=[(0,source)]
        while q:
            dist,u=heapq.heappop(q)
            if dist!=d[u]:continue
            for v,w in graph[u]:
                if dist+w<d[v]:d[v]=dist+w;heapq.heappush(q,(d[v],v))
        return ' '.join('INF' if x==math.inf else str(int(x)) for x in d)
    raise AssertionError(number)

