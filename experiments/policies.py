"""Unlabelled selectors. All ceilings measure the same canonical wire bodies."""
from time import perf_counter_ns as clock

from manyworlds.model import parse,wire_size
from manyworlds.retention import pack,preserve,rank_for_cap,static_keep

PERCENT=(10,20,30)


def priority_tail(parsed):
    # The gateway span covers the full request.
    return sorted(range(len(parsed)),key=lambda i:(
        -int(any(error for s,ns,error in parsed[i][1])),
        -max(ns for s,ns,error in parsed[i][1]),parsed[i][0]))


def select(model,obs,rule,sage_order,sage_ns):
    n=len(obs)
    t=clock()
    sizes=list(map(wire_size,obs))
    sizing=clock()-t
    t=clock()
    ids=[o["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"] for o in obs]
    head=[i for i,tid in enumerate(ids) if 5*int(tid[-14:],16)<2**56]
    head_ns=clock()-t
    t=clock()
    uniform=sorted(range(n),key=lambda i:ids[i])
    uniform_ns=clock()-t
    t=clock()
    tail=priority_tail([parse(o) for o in obs])
    tail_ns=clock()-t
    t=clock()
    static=[i for i,o in enumerate(obs) if static_keep(o,rule)]
    static_ns=clock()-t
    t=clock()
    _,rows=model.encode(obs)
    encode_ns=clock()-t
    args=rows,model.rank,len(model.services),2
    t=clock()
    core,_,_=preserve(*args)
    core_ns=clock()-t
    t=clock()
    scores,_,_=preserve(*args,all_scores=True)
    scores_ns=clock()-t
    t=clock()
    proposed=rank_for_cap(*args,sizes)
    proposed_ns=clock()-t
    yield "full",list(range(n)),0,None
    yield "head20",head,head_ns,None
    yield "collector",static,static_ns,None
    yield "projection",core,encode_ns+core_ns,None
    yield "all_scores",scores,encode_ns+scores_ns,None
    total=sum(sizes)
    equal=sum(sizes[i] for i in core)
    for name,order,base in [
        ("uniform",uniform,uniform_ns),("tail",tail,tail_ns),
        ("unisage",sage_order,sage_ns),("mw",proposed,encode_ns+proposed_ns)]:
        if sorted(order)!=list(range(n)):
            raise ValueError("invalid order for "+name)
        for suffix,cap in ([(str(p),total*p//100) for p in PERCENT]+[("equal",equal)]):
            t=clock()
            keep=pack(order,sizes,cap)
            elapsed=clock()-t
            if sum(sizes[i] for i in keep)>cap:
                raise AssertionError("over budget")
            if name=="mw" and cap>=equal and not set(core).issubset(keep):
                raise AssertionError("lossless core lost despite budget")
            yield name+"_"+suffix,keep,base+sizing+elapsed,cap
