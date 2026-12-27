"""OTLP incident-tail selection. All decisions are functions of unlabelled input."""
from .model import parse, require, scores, uint, winner, wire_size


def preserve(rows, rank, classes, budget, all_scores=False):
    """Return a lossless projection for the model's labels up to budget.

    The leading service's worst surviving score is a floor for the winning
    score. Services that cannot clear this floor cannot win any deletion.
    For everyone else keep their first rank+budget strictly positive votes.
    """
    require(uint(budget,2**31-1),"invalid deletion budget")
    full = scores(rows,rank,classes)
    w = winner(full)
    floor = sum(sorted((v[w] for v in rows), reverse=True)[budget:budget+rank])
    live, indices = [],set()
    for c,value in enumerate(full):
        if not all_scores and (value<floor or (value==floor and c>w)):
            continue
        live.append(c)
        order = sorted((i for i,v in enumerate(rows) if v[c]>0),key=lambda i:-rows[i][c])
        indices.update(order[:rank+budget])
    return sorted(indices),live,floor


def pack(order,sizes,cap):
    chosen=[]
    for i in order:
        if sizes[i]<=cap:
            chosen.append(i)
            cap -= sizes[i]
    return sorted(chosen)


def rank_for_cap(rows, rank, classes, budget, sizes):
    """When storage is hard-capped, balance depth for every plausible winner.

    Missing an observation in the lossless set explicitly forfeits the
    equivalence guarantee. The ordinary auditor still covers the retained set.
    """
    core,active,_ = preserve(rows,rank,classes,budget)
    support=set(core)
    full=scores(rows,rank,classes)
    priority=[(-1,0,0)]*len(rows)
    for c in range(classes):
        order=sorted(range(len(rows)),key=lambda i:(-rows[i][c],sizes[i],i))
        for j,i in enumerate(order):
            if not rows[i][c]:
                break
            p=(int(c in active),-j,full[c]*rows[i][c])
            priority[i]=max(priority[i],p)
    return sorted(range(len(rows)),
                  key=lambda i:(i in support,*priority[i],-sizes[i],-i),reverse=True)


def retain(model,obs,budget=2,cap=None,all_scores=False):
    ids,rows=model.encode(obs)
    sizes=list(map(wire_size,obs))
    args=(rows,model.rank,len(model.services),budget)
    selected,active,floor = preserve(*args,all_scores=all_scores)
    lossless=True
    if cap is not None:
        require(uint(cap,2**63-1),"invalid byte limit")
        if sum(sizes[i] for i in selected)>cap:
            order=rank_for_cap(*args,sizes)
            selected=pack(order,sizes,cap)
            lossless=False
    info={"trace_ids":[ids[i] for i in selected],"active":[model.services[c] for c in active],
          "bytes":sum(sizes[i] for i in selected),"input_bytes":sum(sizes),"winner_floor":floor,
          "equivalence":("all_scores" if all_scores else "diagnoses") if lossless else "unresolved",
          "budget":budget,"model":model.fingerprint}
    return [obs[i] for i in selected],info


def static_keep(obs,rule):
    """Trace-atomic mirror of the generated Collector OTTL policy."""
    _,spans,_=parse(obs)
    cuts=rule["latency_ns"]
    return any(error or (s in cuts and ns>=cuts[s]) for s,ns,error in spans)
