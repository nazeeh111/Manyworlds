"""Shortest deletion path to every possible destination, including no evidence."""
from ..model import digest, require, uint
from .model import label, pools


def cut(ordered,rank,cap):
    """Cheapest in number of records. Never delete anything that helps the target."""
    total=sum(v for v,i in ordered[:rank])
    j=0
    while total>cap:
        total-=ordered[j][0]
        if j+rank<len(ordered):
            total+=ordered[j+rank][0]
        j+=1
    return [i for v,i in ordered[:j]]


def paths(model,rows):
    """Map each attainable destination to one cardinality-minimizing deletion."""
    groups=pools(rows,len(model.services))
    base=[max(sum(v for v,i in a[:model.rank]) for a in g) for g in groups]
    paths={None:[i for i,r in enumerate(rows) if r is not None]}
    for s,threshold in enumerate(base):
        if threshold:
            paths[s]=sorted(i for c,g in enumerate(groups) if c!=s
                            for a in g for i in cut(a,model.rank,threshold-int(c<s)))
    return base,paths


def nearest(model,rows):
    base,dest=paths(model,rows)
    y=label(base)
    if y is None:
        return base,None,None,[]
    target=min((s for s in dest if s!=y),
               key=lambda s:(len(dest[s]),s if s is not None else len(base)))
    return base,y,target,dest[target]


def audit(model,obs,budget=2):
    require(uint(budget,2**31-1),"invalid deletion budget")
    ids,rows=model.encode(obs)
    base,y,t,deleted=nearest(model,rows)
    report=dict(format="manyworlds-proof/3",model=model.fingerprint,incident=digest(obs),
                budget=budget,scores=base,diagnosis=None if y is None else model.services[y],deleted=[])
    if y is None:
        return dict(report,status="unresolved",reason="no positive evidence",certified_through=None)
    if len(deleted)>budget:
        return dict(report,status="stable",certified_through=budget)
    scores=model.scores([r for i,r in enumerate(rows) if i not in deleted])
    require(label(scores)==t,"invalid constructed deletion")
    report["deleted"]=[ids[i] for i in deleted]
    return dict(report,status="flip",after=None if t is None else model.services[t],after_scores=scores,
                certified_through=len(deleted)-1)
