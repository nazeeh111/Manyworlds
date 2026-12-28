"""All trace pivotalities by reverse accumulation over each voting channel.

Forward mass reaches each unsaturated (slots, points) state. A backward value
counts the suffix completions that let this channel's service win. Prefix times
the keep-versus-drop difference gives all grades of one trace's pivotal count.
"""
from math import comb

from ..model import require
from .model import pools
from .count import _pool,_maximum


def _continuations(classes,channels,owner,channel,empty):
    # Holding the owner's score fixed at v, every competitor must respect
    # its own threshold, including a strict inequality for an earlier name.
    rival={}
    for v in classes[owner]:
        ways=empty if v else 0
        for c,dist in enumerate(classes):
            if c!=owner:
                ways*=sum(a for level,a in dist.items() if level+int(c<owner)<=v)
        rival[v]=ways
    others={0:1}
    for k,dist in enumerate(channels[owner]):
        if k!=channel:
            others=_maximum(others,dist)
    return {v:sum(a*rival[max(v,t)] for t,a in others.items()) for v in channels[owner][channel]}


def _backward(seq,rank,weight,x,result):
    layers=[{(0,0):1}]
    for value,i in seq:
        nxt={}
        for (slots,s),p in layers[-1].items():
            left=(slots,s)
            nxt[left]=nxt.get(left,0)+x*p
            if slots+1<rank:
                right=slots+1,s+value
                nxt[right]=nxt.get(right,0)+p
        layers.append(nxt)
    suffix={state:weight[state[1]] for state in layers[-1]}
    free=1
    for j in range(len(seq)-1,-1,-1):
        v,i=seq[j]
        prior={}
        for (slots,s),p in layers[j].items():
            miss=suffix[slots,s]
            keep=weight[s+v]*free if slots+1==rank else suffix[slots+1,s+v]
            result[i]+=p*(keep-miss)
            prior[slots,s]=keep+miss*x
        suffix=prior
        free*=1+x
    return suffix[0,0]


def reverse_pivotal(model,rows):
    c,n=len(model.services),len(rows)
    x=1<<(n+1)
    groups=pools(rows,c)
    channels=[]
    classes=[]
    work={"pool_states":0}
    for group in groups:
        entries=[_pool([w for w,i in seq],(),model.rank,x,work) if seq else {0:1} for seq in group]
        channels.append(entries)
        top={0:1}
        for dist in entries:
            top=_maximum(top,dist)
        classes.append(top)
    empty=(1+x)**rows.count(None)
    encoded=[0]*n
    for s,group in enumerate(groups):
        invariant=None
        for h,seq in enumerate(group):
            if not seq:
                continue
            weight=_continuations(classes,channels,s,h,empty)
            mass=_backward(seq,model.rank,weight,x,encoded)
            require(invariant is None or mass==invariant,"channel continuations disagree")
            invariant=mass
    answer=[]
    limits=[comb(n-1,k) for k in range(n)]
    for value in encoded:
        counts=[(value>>((n+1)*k))&(x-1) for k in range(n)]
        require(value>=0 and value>>(n*(n+1))==0 and
                all(a<=b for a,b in zip(counts,limits)),"invalid influence coefficient")
        answer.append(counts)
    return answer
