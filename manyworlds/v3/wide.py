"""Exact alternative counter for heavily repeated ballots.

Track how many ballots survive, not how many disappear. Pool every identical
weight at once. When a group fills the last rank, count the unobserved suffix
using binomial coefficients. All coefficient arithmetic is explicit.
"""
from collections import Counter
from math import comb

from ..model import require
from .model import pools


def multiply(p,q):
    if len(q)>len(p):
        p,q=q,p
    ans=Counter()
    for j,b in q.items():
        for i,a in p.items():
            ans[i+j]+=a*b
    return ans


def channel(values,r):
    # (number selected, score) -> multiplicity among processed high weights.
    partial=Counter({(0,0):1})
    completed={}
    remaining=len(values)
    for value,amount in sorted(Counter(values).items(),reverse=True):
        remaining-=amount
        nxt=Counter()
        tails={}
        for (used,s),a in partial.items():
            need=r-used
            for i in range(min(need-1,amount)+1):
                nxt[used+i,s+i*value]+=a*comb(amount,i)
            if need>amount:
                continue
            # Among subsets of size n from this group and every weaker group,
            # remove those containing fewer than 'need' of the current value.
            if need not in tails:
                poly={}
                for n in range(need,amount+remaining+1):
                    choices=comb(amount+remaining,n)
                    for i in range(need):
                        choices-=comb(amount,i)*comb(remaining,n-i)
                    if choices:
                        poly[used+n]=choices
                tails[need]=poly
            dest=completed.setdefault(s+need*value,Counter())
            for n,count in tails[need].items():
                dest[n]+=a*count
        partial=nxt
    for (k,s),a in partial.items():
        completed.setdefault(s,Counter())[k]+=a
    return completed


def maxima(a,b):
    """Partition by which side supplies the maximum. Left wins equal keys."""
    result={}
    for left,right,equal in ((a,b,True),(b,a,False)):
        lower=Counter()
        candidates=sorted(right,reverse=True)
        for score in sorted(left):
            while candidates and (candidates[-1]<score or (equal and candidates[-1]==score)):
                lower.update(right[candidates.pop()])
            if lower:
                result.setdefault(score,Counter()).update(multiply(left[score],lower))
    return result


def histogram(model,rows):
    c=len(model.services)
    n=len(rows)
    missed=rows.count(None)
    classes=[]
    groups=pools(rows,c)
    for s,g in enumerate(groups):
        dist={0:Counter({0:1})}
        for seq in sorted(g,key=len):
            if seq:
                dist=maxima(dist,channel([v for v,i in seq],model.rank))
        classes.append({(level,-s if level else -c):poly for level,poly in dist.items()})
    # Begin with the smallest factor so large convolutions occur only once.
    board={(0,-c):Counter({0:1})}
    for q in sorted(classes,key=lambda d:sum(map(len,d.values()))):
        board=maxima(board,q)
    by_id=[Counter() for s in range(c+1)]
    for (value,owner),poly in board.items():
        by_id[-owner].update(poly)
    out=[]
    zeros={j:comb(missed,j) for j in range(missed+1)}
    for a in by_id:
        p=multiply(a,zeros)
        out.append([p[n-d] for d in range(n+1)])
    require(all(sum(col)==comb(n,d) for d,col in enumerate(zip(*out))),"coefficient disagreement")
    return out
