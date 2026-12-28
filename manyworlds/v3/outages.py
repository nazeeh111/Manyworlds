"""Compile whole-trace losses with overlapping causes into a decision diagram.

A cause is an arbitrary set of original ordinal positions. Causes may overlap,
and deleting two of them removes their union. Nodes 0..c-1 are services, c is
lack of evidence. Edges go to earlier nodes. Equal suffixes share one node.
"""
from fractions import Fraction
from functools import lru_cache
from math import comb

from ..model import uint,require
from .model import label,pools


class Exhausted(Exception):
    pass


def diagram(model,rows,groups,limit=250000):
    require(uint(limit,2**63-1),"invalid work limit")
    require(type(groups) is dict and len(groups)<=128 and
            all(type(k) is str and k for k in groups),"expected up to 128 named groups")
    n=len(rows)
    c=len(model.services)
    columns=pools(rows,c)
    active=sum(1<<i for i,v in enumerate(rows) if v)
    masks=[]
    for positions in groups.values():
        require(type(positions) is list and all(uint(p,n-1) for p in positions)
                and len(set(positions))==len(positions),"invalid group positions")
        masks.append(sum(1<<i for i in positions)&active)
    suffix=[0]*(len(masks)+1)
    for i in range(len(masks)-1,-1,-1):
        suffix[i]=suffix[i+1]|masks[i]
    useful=[(s,[(1<<i,w) for w,i in a]) for s,g in enumerate(columns) for a in g if a]
    def scores(alive,only=None):
        answer=[0]*c
        for s,seq in useful:
            if only is not None and s!=only:
                continue
            left=model.rank
            val=0
            for bit,w in seq:
                if bit&alive:
                    left-=1
                    val+=w
                    if left==0:
                        break
            answer[s]=max(answer[s],val)
        return answer

    nodes=[]
    intern={}
    work=dict(visited=0,closed=0,skipped=0,identical=0)
    @lru_cache(None)
    def build(i,alive):
        if work["visited"]>=limit:
            raise Exhausted()
        work["visited"]+=1
        if not alive:
            return c
        high=scores(alive)
        w=label(high)
        if i==len(masks):
            return w
        # The immune rows bound the current leader from below. Even keeping
        # every rival vote cannot overturn it when this closes.
        low=scores(alive&~suffix[i],w)[w]
        if low>0 and all(s==w or v+(s<w)<=low for s,v in enumerate(high)):
            work["closed"]+=1
            return w
        no=build(i+1,alive)
        yes=build(i+1,alive&~masks[i])
        if no==yes:
            work["skipped"]+=1
            return no
        triple=i,no,yes
        if triple not in intern:
            intern[triple]=c+1+len(nodes)
            nodes.append(triple)
        else:
            work["identical"]+=1
        return intern[triple]
    try:
        root=build(0,active)
    except Exhausted:
        return dict(status="unresolved",work=work)
    work["cache_hits"]=build.cache_info().hits
    return dict(status="complete",groups=list(groups),services=list(model.services),root=root,
                nodes=nodes,work=work)


def distribution(graph):
    """Coefficient k counts assignments with exactly k failed groups."""
    require(graph["status"]=="complete","incomplete graph")
    n=len(graph["groups"])
    terminals=len(graph["services"])+1
    x=1<<(n+1)
    # A skipped variable is free. Its contribution is 1+x even on a collapsed edge.
    values=[]
    for t in range(terminals):
        values.append((n,[int(s==t) for s in range(terminals)]))
    for i,no,yes in graph["nodes"]:
        j,a=values[no]
        k,b=values[yes]
        require(i<j and i<k,"variable order")
        lo=(1+x)**(j-i-1)
        hi=x*(1+x)**(k-i-1)
        values.append((i,[lo*u+hi*v for u,v in zip(a,b)]))
    before,sums=values[graph["root"]]
    coeff=[]
    for p in sums:
        p*=(1+x)**before
        coeff.append([(p>>((n+1)*d))&(x-1) for d in range(n+1)])
    require(all(sum(col)==comb(n,d) for d,col in enumerate(zip(*coeff))),"group count conservation")
    return coeff


def probabilities(graph,rates):
    """Exact rational probabilities under independent causes, not independent traces."""
    require(graph["status"]=="complete" and set(rates)==set(graph["groups"]),"one rate per group")
    probs=[Fraction(str(rates[k])) for k in graph["groups"]]
    require(all(0<=v<=1 for v in probs),"probability out of range")
    c=len(graph["services"])+1
    board=[[Fraction(int(i==j)) for j in range(c)] for i in range(c)]
    for i,no,yes in graph["nodes"]:
        p=probs[i]
        board.append([a+p*(b-a) for a,b in zip(board[no],board[yes])])
    return board[graph["root"]]


def group_paths(graph):
    """One shortest list of failed groups to each attainable terminal."""
    require(graph["status"]=="complete","incomplete graph")
    c=len(graph["services"])+1
    paths=[{i:[]} for i in range(c)]
    for i,no,yes in graph["nodes"]:
        out=dict(paths[no])
        for w,p in paths[yes].items():
            if w not in out or len(p)+1<len(out[w]):
                out[w]=[graph["groups"][i],*p]
        paths.append(out)
    root=paths[graph["root"]]
    return [root.get(i) for i in range(c)]
