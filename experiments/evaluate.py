"""Replay retention and verification on later incidents, one paired record per case."""
import argparse
from itertools import chain
from pathlib import Path
import statistics
from time import perf_counter_ns as clock

import numpy as np

from manyworlds.audit import solve
from manyworlds.model import Model,scores,winner,wire_size
from .freeze import verify
from .io import labels,read,write,sha,stream
from .native import Kernel,count
from .policies import select
from .unisage import LOCK


def analyze(rows,r,c,truth,engine,reps,rounds):
    result=solve(rows,r,c,2)
    timings=[]
    for _ in range(3):
        t=clock()
        solve(rows,r,c,2)
        timings.append(clock()-t)
    portable=int(statistics.median(timings))
    status=result["status"]
    if status=="unresolved":
        native={}
    else:
        native=engine.time(rows,c,r,len(result["removed"]) or 3,reps=reps,rounds=rounds)
    correct=bool(rows) and result["winner"]==truth
    return dict(n=len(rows),winner=result["winner"],correct=correct,status=status,
                stable_correct=correct and status=="stable",stable_wrong=(not correct and status=="stable"),
                depth=len(result["removed"]) if result["removed"] else None,
                work=result["work"],empty=not rows,solver_ns=portable,native_ns=native)


def argmax_all(engine,rows,c,r):
    scores=engine.worlds(rows,c,r)
    return np.frombuffer(scores,dtype=np.int32).reshape(-1,c).argmax(axis=1)


def evaluate(models,obs,truth,sage,rule,engine,short=False):
    model=models["joint"]
    c=len(model.services)
    y=model.services.index(truth["service"])
    sizes=list(map(wire_size,obs))
    n=len(obs)
    assert sum(sizes)>0 and len(sage["order"])==n
    base_rows=model.encode(obs)[1]
    full=argmax_all(engine,base_rows,c,model.rank)
    positives=set(truth["injected_indices"])
    methods={}
    cache={}
    for name,keep,selection,cap in select(model,obs,rule,sage["order"],sage["ns"]):
        # The selector cannot read the intervention manifest. The evaluator
        # takes its output and recomputes the classifier on the retained bytes.
        key=tuple(keep)
        if key not in cache:
            subset=[obs[i] for i in keep]
            t=clock()
            actual=model.encode(subset)[1]
            encoding=clock()-t
            if actual!=[base_rows[i] for i in keep]:
                raise AssertionError("survivor feature drift")
            report=analyze(actual,model.rank,c,y,engine,2 if short else 36,1 if short else 5)
            live=set(keep)
            lifted=[v if i in live else (0,)*c for i,v in enumerate(base_rows)]
            predicted=argmax_all(engine,lifted,c,model.rank)
            wrong=int(np.count_nonzero(predicted!=full))
            if int(predicted[0])!=report["winner"] or (wrong and name in ("projection","all_scores")):
                raise AssertionError("retention broken")
            if report["status"]=="stable" and np.any(predicted!=predicted[0]):
                raise AssertionError("false certificate on retained stream")
            if report["status"]=="flip":
                distance=1 if np.any(predicted[1:n+1]!=predicted[0]) else (2 if np.any(predicted!=predicted[0]) else None)
                if distance!=report["depth"]:
                    raise AssertionError("incorrect radius after storage")
            cache[key]=dict(report,bytes=sum(sizes[i] for i in keep),kept=keep,
                            injected_retained=len(live&positives),encode_ns=encoding,changed_worlds=wrong)
        methods[name]=dict(cache[key],select_ns=selection,cap=cap)
        if name in ("projection","all_scores") and methods[name]["changed_worlds"]:
            raise AssertionError("lossless projection mismatch")
    ablations={}
    for name,m in models.items():
        rows=base_rows if name=="joint" else m.encode(obs)[1]
        record=analyze(rows,m.rank,c,y,engine,3 if short else 60,1 if short else 5)
        record["rank"]=m.rank
        record["budget_profile"]={}
        for k in (1,2,4,8):
            r=solve(rows,m.rank,c,k)
            record["budget_profile"][str(k)]=dict(status=r["status"],through=r["through"],**r["work"])
        ablations[name]=record
    return dict(methods=methods,ablations=ablations,truth=truth["service"],fault=truth["type"],
                shift=truth["shift"],injected=len(positives),size=sum(sizes),worlds=count(n))


def run(args):
    if args.split=="test":
        verify()
    models={p:Model.read(Path("weights")/(p+".json")) for p in ["joint","matched","best_erm"]}
    engine=Kernel()
    target=labels(args.data,args.split)
    policy=read("otel/rule.json")
    if policy["model"]!=models["joint"].fingerprint:
        raise ValueError("rule belongs to different model")
    expected=read(args.data/f"{args.split}.capture.json")["raw_sha256"]
    adapter=sha(Path(__file__).with_name("unisage.py"))
    code=sha(__file__)
    n=0
    for i,(key,obs) in enumerate(stream(args.data,args.split)):
        if args.max is not None and i>=args.max:
            break
        if i%args.step!=args.start:
            continue
        dest=args.out/(key+".json")
        sage_path=args.sage/(key+".json")
        if not sage_path.exists() and args.available:
            continue
        sage=read(sage_path)
        if sage["input"]!=expected or sage["pin"]!=LOCK["commit"] or sage["adapter"]!=adapter:
            raise ValueError("stale sampler order "+key)
        identity={"id":key,"data":expected,"evaluator":code,"unisage":sha(sage_path),"model":models["joint"].fingerprint}
        if dest.exists():
            old=read(dest)
            if any(identity[k]!=old[k] for k in identity) or len(old["methods"])!=21:
                raise ValueError("stale or incomplete checkpoint "+key)
        else:
            result=evaluate(models,obs,target[key],sage,policy,engine,short=args.split=="dev")
            if len(result["methods"])!=21:
                raise AssertionError("missing policies")
            write(dest,dict(**identity,**result))
        if n%16==0:
            print("scored",key,flush=True)
        n+=1
    print("complete",n,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--split",choices=["test","dev"],default="test")
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--sage",type=Path,default=Path(".work/runs/unisage"))
    ap.add_argument("--out",type=Path,default=Path(".work/runs/cases"))
    ap.add_argument("--max",type=int)
    ap.add_argument("--available",action="store_true",help="only already materialized UniSage inputs")
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    run(ap.parse_args())
