"""Paired byte budgets with raw-only and raw-plus-vote comparisons."""
import argparse
from pathlib import Path
from time import thread_time_ns as clock

import check_v3
from experiments.io import read,sha,write,labels
from experiments.policies import priority_tail
from experiments.native import masks
from manyworlds.model import canonical,digest,load_json,parse,require,wire_size
from manyworlds.retention import pack,static_keep
from manyworlds.v2.archive import capped,optimize
from manyworlds.v3 import Model,label
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.audit import nearest
from round2.collector import RULE
from .calibrate import WEIGHTS
from .capture import DATA,stream
from .native import Batch,dense
from .samplers import check_sage,sage_stamp
from .timing import Clock
from .trial import RUN,name

CAPS=(5,10,20)


def predict(model,rows):
    start=clock()
    base,w,t,cut=nearest(model,rows)
    elapsed=clock()-start
    return dict(label=name(model,w),scores=base,depth=len(cut) if w is not None else None,
                stable=w is not None and len(cut)>2,verify_ns=elapsed)


def matrix(batch,rows):
    z=batch.worlds(rows)
    return [label(z[j:j+batch.c]) for j in range(0,len(z),batch.c)]


def differences(a,b):
    cuts=(0,1,49,1177)
    require(len(a)==len(b)==1177,"mask count")
    return [sum(x!=y for x,y in zip(a[i:j],b[i:j])) for i,j in zip(cuts,cuts[1:])]


def measurements(model,obs,sage,rule,bench,seed,reps):
    batch=bench.batch
    t=clock()
    sizes=[wire_size(o) for o in obs]
    sizing=clock()-t
    total=sum(sizes)
    caps={k:total*k//100 for k in CAPS}
    t=clock()
    source=Encoder(model,obs)
    setup=clock()-t
    rows=source.rows
    original=matrix(batch,rows)
    ids=source.ids
    require(original[0]==label(model.scores(rows)),"batch diagnosis")
    payloads=[(canonical(o["traces"]),canonical(o["logs"])) for o in obs]
    out={}

    def record(key,keep,cost,cap=None,frame=None,extra=None):
        require(len(set(keep))==len(keep) and keep==sorted(keep) and
                all(0<=i<len(obs) for i in keep),"invalid selection")
        expected_raw=sum(sizes[i] for i in keep)
        charge=len(frame) if frame is not None else expected_raw
        require(cap is None or charge<=cap,"byte budget")
        t=clock()
        if frame is None:
            view=[dict(traces=load_json(payloads[i][0]),logs=load_json(payloads[i][1])) for i in keep]
            selected=model.encode(view)[1]
        else:
            source_id,names,selected,raw=decode(model,frame)
        encoding=clock()-t
        if frame is not None:
            require(source_id==digest(obs) and ids==names and selected==rows and
                    sorted(raw)==keep and all(obs[i]==v for i,v in raw.items()),"frame decoding")
            checked,actual=check_v3.read_frame(spec,obs,frame)
            require(actual==keep and checked==rows,"independent frame parser")
        else:
            require(selected==[rows[j] for j in keep],"raw re-encoding")
        p=predict(model,selected)
        partial=[q if i in keep else None for i,q in enumerate(rows)]
        projected=matrix(batch,partial)
        raw_result=predict(model,[rows[j] for j in keep])
        changes=differences(original,projected)
        if frame is not None:
            require(p["label"]==name(model,original[0]),"compressed replay")
        else:
            require(p["label"]==name(model,projected[0]),"raw replay")
        score_changes=[0,0,0] if frame is not None else changes
        for level in (0,1,2):
            if extra is not None and extra.get("certified_through") is not None and level<=extra["certified_through"]:
                require(not score_changes[level],"invalid raw guarantee")
        depth=min(3,p["depth"] or 3)
        timing=bench.compare(selected,depth,seed,reps)
        out[key]=dict(**p,keep=keep,bytes=charge,raw_bytes=expected_raw,cap=cap,decode_ns=encoding,
                      select_ns=cost,kernels_ns=timing,changes=score_changes,
                      raw_label=raw_result["label"],raw_depth=raw_result["depth"],raw_changes=changes,
                      uses_summary=frame is not None,summary_digest=digest_bytes(frame) if frame else None,
                      extra=extra or {})

    def digest_bytes(frame):
        from hashlib import sha256
        return sha256(frame).hexdigest()

    spec=read(WEIGHTS)
    record("full",list(range(len(obs))),0)
    t=clock()
    head=[i for i,tid in enumerate(ids) if int(tid[-14:],16)*5<2**56]
    record("head20",head,clock()-t)
    t=clock()
    static=[i for i,o in enumerate(obs) if static_keep(o,rule)]
    record("collector",static,clock()-t)
    t=clock()
    encoded=dense(model.encode(obs)[1],len(model.services))
    exact=optimize(batch.model,encoded,sizes,2)
    cost=clock()-t+sizing
    record("raw_certified",exact[0],cost,extra=exact[1])
    for pct,cap in caps.items():
        t=clock()
        keep,detail=capped(batch.model,encoded,sizes,cap,2,exact)
        record("raw_cap_"+str(pct),keep,cost+clock()-t,cap,extra=detail)

    t=clock()
    uniform=sorted(range(len(obs)),key=lambda j:ids[j])
    uniform_time=clock()-t
    t=clock()
    tail=priority_tail([parse(o) for o in obs])
    tail_time=clock()-t
    for key,order,duration in (("uniform",uniform,uniform_time),("tail",tail,tail_time),
                              ("unisage",sage["order"],sage["ns"])):
        for pct,cap in caps.items():
            t=clock()
            keep=pack(order,sizes,cap)
            record(key+"_"+str(pct),keep,duration+sizing+clock()-t,cap)
            if pct in (10,20):
                require(source.minimum<=cap,"vote summary cannot fit")
                t=clock()
                chosen=pack(order,source.costs,cap-source.minimum)
                frame=source.serialize(chosen)
                record("with_"+key+"_"+str(pct),chosen,setup+duration+clock()-t,cap,frame)

    t=clock()
    frame,detail=source.build()
    record("votes",[],setup+clock()-t,frame=frame)
    for utility in ("pivotal","score","count"):
        for pct,cap in caps.items():
            if utility!="pivotal" and pct==5:
                continue
            # Recompute impact for each budget. No free warm cache on the second policy.
            source._values=None
            t=clock()
            frame,detail=source.build(cap,utility=utility)
            elapsed=clock()-t
            require(frame is not None,"summary exceeds budget")
            record(utility+"_"+str(pct),detail["kept"],setup+elapsed,cap,frame,
                   dict(optimal=detail["utility_optimal"],states=detail["selection_states"]))
    return out


def run(split,folder,limit,start,step,reps):
    require(0<=start<step,"shard range")
    if split=="test":
        from .freeze import verify
        verify()
    model=Model.read(WEIGHTS)
    rule=read(RULE)
    stamp=sage_stamp(split)
    bench=Clock(Batch(model))
    root=folder/"retention"
    root.mkdir(exist_ok=True,parents=True)
    y=labels(DATA,split)
    for i,row in enumerate(stream(split)):
        if limit is not None and i>=limit:
            break
        if i%step!=start:
            continue
        key=row["id"]
        obs=row["arms"]["incident"]
        order=read(folder/"sage"/(key+".json"))
        check_sage(order,stamp,key)
        marker=dict(input=digest(obs),ranking=digest(order),seed=48932+i,model=model.fingerprint,
                    reps=reps,runner=sha(__file__),backend=sha("experiments/owner.cpp"))
        path=root/(key+".json")
        if path.exists():
            earlier=read(path)
            require(earlier["id"]==key and earlier["stamp"]==marker,"stale retention result")
            continue
        methods=measurements(model,obs,order,rule,bench,marker["seed"],reps)
        # Truth is used for scoring only, after all retention decisions.
        target=y[key]
        injected=set(target["injected_indices"])
        for v in methods.values():
            v["correct"]=v["label"]==target["service"]
            v["injected_kept"]=len(injected.intersection(v["keep"]))
        part=path.with_suffix(".partial")
        write(part,dict(id=key,stamp=marker,methods=methods,injected=len(injected)))
        part.replace(path)
        if (i-start)%(step*8)==0:
            print(key,len(methods),methods["full"]["kernels_ns"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--split",choices=("test","cal"),default="test")
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--max",type=int)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    ap.add_argument("--reps",type=int,default=24)
    a=ap.parse_args()
    run(a.split,a.out,a.max,a.start,a.step,a.reps)
