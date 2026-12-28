"""Retrospective exercise on the fixed Nezha mapping from v2. No new fitting."""
import argparse
from math import comb
from pathlib import Path
from time import thread_time_ns as cpu

from experiments.io import read,write,sha
from manyworlds.model import digest,require
from manyworlds.v3 import Model,label,spectrum,paths
from manyworlds.v3.wide import histogram
from round2.nezha_features import load
from round2.transfer import relay_codes
from .calibrate import WEIGHTS


def encode(q,reference):
    names=tuple(q["services"])
    model=Model(names,reference.rank,{},reference.votes,reference.fingerprint)
    rows=[]
    for observation in q["rows"]:
        mapping=relay_codes(observation,q["floors"])
        rows.append(model.route([mapping.get(j,0) for j in range(len(names))]))
    return model,rows


def evaluate(case,reference):
    model,rows=encode(case,reference)
    n=len(rows)
    st=cpu()
    explicit=histogram(model,rows)
    wide=cpu()-st
    start=cpu()
    result=spectrum(model,rows)
    packed=cpu()-start
    require(result["counts"]==explicit,"independent distribution mismatch "+case["id"])
    base,choices=paths(model,rows)
    w=label(base)
    for i,mass in enumerate(explicit):
        candidate=i if i<len(model.services) else None
        distance=next((j for j,v in enumerate(mass) if v),None)
        if distance is None:
            require(candidate not in choices,"unattainable")
        else:
            gone=set(choices[candidate])
            require(distance==len(gone) and label(model.scores([v for j,v in enumerate(rows) if j not in gone]))==candidate,
                    "minimum distance")
    d=min((len(v) for c,v in choices.items() if c!=w),default=None)
    target=model.services.index(case["truth"])
    return dict(id=case["id"],traces=n,services=len(model.services),label=model.services[w] if w is not None else None,
                truth=case["truth"],correct=w==target,stable=d is not None and d>2,depth=d,
                active=n-rows.count(None),counts_sha256=digest(explicit),coefficients=(len(model.services)+1)*(n+1),
                by_deleted=explicit[target],packed_ns=packed,wide_ns=wide,worlds=1<<n)


def run(folder,out):
    ref=Model.read(WEIGHTS)
    folder.mkdir(parents=True,exist_ok=True)
    cases=[]
    for q in load("later"):
        p=folder/(q["id"]+".json")
        signature=digest(dict(case=digest(q),model=ref.fingerprint,source=sha(__file__),
                              wide=sha("manyworlds/v3/wide.py")))
        if not p.exists():
            r=evaluate(q,ref)
            tmp=p.with_suffix(".partial")
            write(tmp,dict(signature=signature,**r))
            tmp.replace(p)
        z=read(p)
        require(z["signature"]==signature,"stale external results")
        cases.append(z)
        print(z["id"],z["traces"],z["active"],z["packed_ns"],z["wide_ns"],flush=True)
    require(len(cases)==49,"external cohort")
    result=dict(cases=cases,n=len(cases),correct=sum(z["correct"] for z in cases),
                stable_wrong=sum(z["stable"] and not z["correct"] for z in cases),
                stable_correct=sum(z["stable"] and z["correct"] for z in cases),
                unsupported=sum(z["label"] is None for z in cases),largest=max(z["traces"] for z in cases),
                coefficients=sum(z["coefficients"] for z in cases),traces=sum(z["traces"] for z in cases),
                model=ref.fingerprint,source=sha("v2/data/nezha-later.json.gz"))
    write(out,result)
    print({k:v for k,v in result.items() if k!="cases"},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--cache",type=Path,default=Path(".work/external3"))
    p.add_argument("--out",type=Path,default=Path("v3/results/external.json"))
    a=p.parse_args()
    run(a.cache,a.out)
