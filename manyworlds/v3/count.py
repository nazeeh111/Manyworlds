"""Exact outcome counts for all cardinalities. All arithmetic uses Python integers.

Digit k counts the k-deletion worlds. The radix strictly exceeds the total
number of assignments. Multiplication therefore implements convolution with
no carries, even when the two operands contain binomial coefficients.
"""
from math import comb
from fractions import Fraction

from ..model import require, uint
from .model import pools


def _maximum(left,right):
    """Distribution of max on two disjoint sets of variables, including ties."""
    a=b=previous=0
    out={}
    for score in sorted(left.keys()|right.keys()):
        a+=left.get(score,0)
        b+=right.get(score,0)
        mass=a*b
        if mass!=previous:
            out[score]=mass-previous
        previous=mass
    return out


def _pool(free,fixed,rank,x,work):
    """Read strongest first. After rank keep decisions, all later votes are irrelevant."""
    live={(0,0):1}
    closed={}
    remaining=len(free)
    for strength,optional in sorted([(w,1) for w in free]+[(w,0) for w in fixed],reverse=True):
        remaining-=optional
        nxt={}
        for (used,score),mass in live.items():
            work["pool_states"]+=1
            if optional:
                key=used,score
                nxt[key]=nxt.get(key,0)+mass*x
            s=score+strength
            if used+1==rank:
                closed[s]=closed.get(s,0)+mass*(1+x)**remaining
            else:
                key=used+1,s
                nxt[key]=nxt.get(key,0)+mass
        live=nxt
    for (_,score),mass in live.items():
        closed[score]=closed.get(score,0)+mass
    return closed


def _conditional(groups,fixed,rank,x,work):
    board={(0,0):1}
    for c,group in enumerate(groups):
        dist={0:1}
        for h,seq in enumerate(group):
            known=fixed.get((c,h),())
            if seq or known:
                local=_pool([v for v,_ in seq],known,rank,x,work)
                dist=_maximum(dist,local)
        work["service_scores"]+=len(dist)
        # Positive ties favor the smallest ordinal. A zero score has no owner.
        board=_maximum(board,{(v,-c if v else 0):m for v,m in dist.items()})
    out=[0]*(1+len(groups))
    for (v,minus_c),mass in board.items():
        out[-minus_c if v else -1]+=mass
    return out


def _finish(out,n,work):
    width=n+1
    mask=(1<<width)-1
    hist=[[(value>>(width*k))&mask for k in range(n+1)] for value in out]
    require(all(sum(column)==comb(n,k) for k,column in enumerate(zip(*hist))),"count conservation")
    return dict(status="complete",size=n,counts=hist,work=work)


def _one(groups,rank,n,unused,known=None):
    x=1<<(n+1)
    work=dict(pool_states=0,service_scores=0,branches=1)
    result=_conditional(groups,known or {},rank,x,work)
    return _finish([m*(1+x)**unused for m in result],n,work)


def spectrum(model,rows):
    """Counts of each diagnosis by number deleted. Last row is no evidence."""
    return _one(pools(rows,len(model.services)),model.rank,len(rows),rows.count(None))


def condition(groups_of_votes,services,rank,limit=4096):
    """Generalization for a multi-owner model. Branch only on shared variables."""
    private=[]
    common=[]
    for votes in groups_of_votes:
        if len(votes)>1:
            require(len(set(s for s,h,v in votes))==len(votes),"duplicate owner")
            common.append(votes)
        else:
            private.append(votes[0] if votes else None)
    total=1<<len(common)
    require(uint(limit,2**63-1),"invalid branch limit")
    if total>limit:
        return dict(status="unresolved",branches=total)
    n=len(groups_of_votes)
    x=1<<(n+1)
    groups=[[[] for _ in range(3)] for _ in range(services)]
    for i,v in enumerate(private):
        if v is not None:
            s,h,w=v
            groups[s][h].append((w,i))
    partial=[0]*(services+1)
    work=dict(pool_states=0,service_scores=0,branches=total)
    for mask in range(total):
        fixed={}
        for j,votes in enumerate(common):
            if not mask>>j&1:
                for s,h,w in votes:
                    fixed.setdefault((s,h),[]).append(w)
        ans=_conditional(groups,fixed,rank,x,work)
        for i,mass in enumerate(ans):
            partial[i]+=mass<<(mask.bit_count()*(n+1))
    return _finish([m*(1+x)**private.count(None) for m in partial],n,work)


def pivotal(model,rows):
    """How often does adding each trace change the winner, over all coalitions?

    The owner is the only class that can gain. Its net gain in wins therefore
    counts label changes in the paired worlds, without a second joint diagram.
    """
    n=len(rows)
    groups=pools(rows,len(model.services))
    result=[]
    seen={}
    for i,row in enumerate(rows):
        if row is None:
            result.append([0]*n)
            continue
        if row not in seen:
            c,h,w=row
            subset=[group.copy() for group in groups]
            subset[c][h]=[entry for entry in groups[c][h] if entry[1]!=i]
            absent=_one(subset,model.rank,n-1,rows.count(None))["counts"][c]
            present=_one(subset,model.rank,n-1,rows.count(None),{(c,h):[w]})["counts"][c]
            gains=[a-b for a,b in zip(present,absent)]
            require(all(0<=m<=comb(n-1,k) for k,m in enumerate(gains)),"pivotality range")
            seen[row]=gains
        result.append(seen[row])
    return result


def integrated(counts):
    """Mean pivotal probability under a uniform random arrival order."""
    n=len(counts)
    return sum((Fraction(v,comb(n-1,k)*n) for k,v in enumerate(counts) if v),Fraction())


def probability(counts,loss):
    """Evaluate a row at independent trace loss probability loss."""
    n=len(counts)-1
    require(0<=loss<=1,"loss must be in [0, 1]")
    return sum(v*loss**k*(1-loss)**(n-k) for k,v in enumerate(counts))
