"""Paired later-incident trial. One common v2 model for every selector."""
import argparse
import hashlib
from pathlib import Path
from time import perf_counter_ns as clock

from experiments.challenge import require
from experiments.io import labels, read, sha, stream, write
from experiments.native import count
from manyworlds.audit import solve as original_solve
from manyworlds.model import Model as Original, wire_size
from manyworlds.retention import preserve
from manyworlds.v2.audit import solve
from manyworlds.v2.model import Model
from .challenge import DATA, RUN
from .native import Kernel
from .policies import BUDGET, select
from .unisage import identity, validate

WEIGHTS=Path("v2/weights")
REGIMES=("joint","erm","pooled")
RULE=Path("v2/otel/rule.json")


def predictions(matrix,c):
    return bytes(q.index(max(q)) for q in (matrix[j:j+c] for j in range(0,len(matrix),c)))


def measure(model,rows,truth,kernel,reps=32,rounds=5):
    t=clock()
    result=solve(model,rows,BUDGET)
    solve_ns=clock()-t
    depth=result["certified_through"]+1
    y=model.services.index(truth)
    w=result["winner"]
    a=predictions(kernel.worlds(model,rows),len(model.services))
    nearest=1 if any(v!=w for v in a[1:1+len(rows)]) else (2 if any(v!=w for v in a) else 3)
    require(result["status"]!="unresolved" and w==a[0] and depth==nearest,"portable vs native depth")
    costs=kernel.time(model,rows,depth,reps,rounds)
    correct=bool(result["scores"][w]) and w==y
    return dict(label=model.services[w],correct=correct,positive=bool(result["scores"][w]),
                scores=result["scores"],stable_correct=correct and depth==3,
                stable_wrong=not correct and depth==3,depth=depth,work=result["work"],
                portable_ns=solve_ns,kernels_ns=costs),a


def trial(obs,truth,models,v1,rule,sage,kernel,reps,rounds):
    prices=list(map(wire_size,obs))
    y=truth["service"]
    m=models["joint"]
    c=len(m.services)
    out={}
    baselines={}
    t=clock()
    _,old=v1.encode(obs)
    old_encoding=clock()-t
    t=clock()
    result=original_solve(old,v1.rank,c,BUDGET)
    old_audit=clock()-t
    label=v1.services[result["winner"]]
    old_projection=preserve(old,v1.rank,c,BUDGET)[0]
    old_correct=label==y and max(result["scores"])>0
    baselines["v1"]=dict(label=label,correct=old_correct,stable_correct=old_correct and result["status"]=="stable",
                       stable_wrong=not old_correct and result["status"]=="stable",status=result["status"],
                       work=result["work"],projection_bytes=sum(prices[i] for i in old_projection),
                       encode_ns=old_encoding,portable_ns=old_audit)
    for family in ("erm","pooled"):
        other=models[family]
        t=clock()
        _,rows=other.encode(obs)
        encoding=clock()-t
        record,_=measure(other,rows,y,kernel,reps=reps,rounds=rounds)
        baselines[family]=dict(record,encode_ns=encoding)
    full=None
    reference=None
    for name,keep,selection,cap,detail in select(m,obs,rule,sage):
        require(keep==sorted(set(keep)) and all(0<=i<len(obs) for i in keep),"bad trace selection")
        size=sum(prices[i] for i in keep)
        require(cap is None or size<=cap,"hard byte limit exceeded")
        view=[obs[i] for i in keep]
        t=clock()
        _,rows=m.encode(view)
        encoding=clock()-t
        record,local=measure(m,rows,y,kernel,reps=reps,rounds=rounds)
        if name=="full":
            full,reference=local,rows
        if full is None:
            raise AssertionError("no full baseline")
        # Compare exact labels under every original deletion. Removing an
        # absent trace is a no-op. The permitted label can change with D.
        padding=(0,)*(m.width*c)
        lifted=[row if i in keep else padding for i,row in enumerate(reference)]
        require([lifted[i] for i in keep]==rows,"re-encoding changed trace ballots")
        replay=predictions(kernel.worlds(m,lifted),c)
        require(len(replay)==count(len(obs)) and replay[0]==local[0],"projection shape")
        differences=[sum(p!=q for p,q in zip(replay[a:b],full[a:b]))
                     for a,b in ((0,1),(1,1+len(obs)),(1+len(obs),len(full)))]
        certified=detail.get("certified_through")
        if certified is not None:
            require(not any(differences[:1+certified]),"false archive certificate")
        if name=="all_scores":
            require(bytes(kernel.worlds(m,lifted))==bytes(kernel.worlds(m,reference)),"changed projected scores")
        out[name]=dict(record,keep=keep,bytes=size,cap=cap,disagreements=differences,
                       encode_ns=encoding,selection_ns=selection,extra=detail,
                       injected_kept=len(set(keep).intersection(truth["injected_indices"])))
    return dict(truth=y,stratum=truth["stratum"],kind=truth["type"],methods=out,models=baselines,
                bytes=sum(prices),price=prices,injected=len(truth["injected_indices"]),
                labels_sha256=hashlib.sha256(full).hexdigest())


def run(split,out,limit,start,step,reps,rounds):
    require(0<=start<step,"invalid shard")
    models={name:Model.read(WEIGHTS/(name+".json")) for name in REGIMES}
    v1=Original.read("weights/joint.json")
    rule=read(RULE)
    require(rule["model"]==models["joint"].fingerprint,"mismatched collector rule")
    assignment=labels(DATA,split)
    stamp=identity(DATA,split)
    run_id=dict(freeze=sha(DATA/"freeze.json") if split=="test" else None,runner=sha(__file__),
                policy=sha("round2/policies.py"),reps=reps,rounds=rounds,
                model=models["joint"].fingerprint,telemetry=stamp["input"])
    kernel=Kernel()
    folder=out/"trials"
    folder.mkdir(parents=True,exist_ok=True)
    for i,(key,obs) in enumerate(stream(DATA,split)):
        if limit and i>=limit:
            break
        if i%step!=start:
            continue
        path=folder/(key+".json")
        if path.exists():
            previous=read(path)
            require(all(previous[k]==v for k,v in run_id.items()) and previous["id"]==key,"stale trial")
            continue
        sage=read(out/"sage"/(key+".json"))
        validate(sage,stamp,key)
        record=trial(obs,assignment[key],models,v1,rule,sage,kernel,reps,rounds)
        part=path.with_suffix(".partial")
        write(part,dict(id=key,**run_id,**record))
        part.replace(path)
        if (i-start)%(step*12)==0:
            print(key,record["methods"]["full"]["kernels_ns"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--split",choices=("dev","test"),default="test")
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    ap.add_argument("--max",type=int)
    ap.add_argument("--reps",type=int,default=32)
    ap.add_argument("--rounds",type=int,default=5)
    a=ap.parse_args()
    run(a.split,a.out,a.max,a.start,a.step,a.reps,a.rounds)
