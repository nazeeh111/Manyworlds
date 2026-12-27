"""Unlabelled selection and accounting. All prices are OTLP JSON bytes."""
from time import perf_counter_ns as clock

from experiments.policies import priority_tail
from manyworlds.model import parse, wire_size
from manyworlds.retention import pack, static_keep
from manyworlds.v2.archive import Problem, capped, indices, optimize

BUDGET=2
LIMITS=(10,20,30)


def select(model,obs,rule,sage):
    t=clock()
    sizes=[wire_size(x) for x in obs]
    sizing=clock()-t
    n=len(obs)
    t=clock()
    ids=[x["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"] for x in obs]
    head=[i for i,tid in enumerate(ids) if 5*int(tid[-14:],16)<2**56]
    head_ns=clock()-t
    t=clock()
    shuffle=sorted(range(n),key=lambda i:ids[i])
    uniform_ns=clock()-t
    t=clock()
    tail=priority_tail([parse(x) for x in obs])
    tail_ns=clock()-t
    t=clock()
    static=[i for i,x in enumerate(obs) if static_keep(x,rule)]
    static_ns=clock()-t
    t=clock()
    _,rows=model.encode(obs)
    encode_ns=clock()-t
    t=clock()
    problem=Problem(model,rows,sizes,BUDGET)
    projection=indices(problem.projection())
    projection_ns=clock()-t
    t=clock()
    exact=optimize(model,rows,sizes,BUDGET)
    solve_ns=clock()-t
    archive_ns=encode_ns+sizing+solve_ns
    kept,detail=exact
    yield "full",list(range(n)),0,None,{}
    yield "head20",head,head_ns,None,{}
    yield "collector",static,static_ns,None,{}
    yield "all_scores",projection,encode_ns+projection_ns,None,{"certified_through":BUDGET}
    yield "archive",kept,archive_ns,None,dict(detail,select_only_ns=solve_ns)
    total=sum(sizes)
    caps=[(str(v),v*total//100) for v in LIMITS]
    same=sum(sizes[i] for i in kept)
    for suffix,cap in caps+[("equal",same)]:
        for name,order,base in [("uniform",shuffle,uniform_ns),("tail",tail,tail_ns),
                                ("unisage",sage["order"],sage["ns"])]:
            if sorted(order)!=list(range(n)):
                raise ValueError("invalid order for "+name)
            t=clock()
            chosen=pack(order,sizes,cap)
            elapsed=clock()-t
            yield name+"_"+suffix,chosen,sizing+base+elapsed,cap,{}
        if suffix!="equal":
            t=clock()
            chosen,info=capped(model,rows,sizes,cap,BUDGET,exact)
            elapsed=clock()-t
            yield "mw_"+suffix,chosen,archive_ns+elapsed,cap,info
