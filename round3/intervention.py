"""Paired observations. Deleting a trace never performs a service repair."""
import argparse
import json
from pathlib import Path
from experiments.io import labels,write
from manyworlds.model import parse,require
from manyworlds.v3 import Model,label
from .calibrate import WEIGHTS
from .capture import ARMS,DATA,stream
from .trial import name


def raw_effect(obs,target,indices):
    times=[]
    errors=0
    gateway_ns=0
    for j in indices:
        tid,spans,_=parse(obs[j])
        service=dict((s,(duration,error)) for s,duration,error in spans)
        times.append(service[target][0])
        duration,err=service["gateway"]
        errors+=bool(err)
        gateway_ns+=duration
    return dict(worker_ns=sum(times),gateway_ns=gateway_ns,errors=errors)


def paired(row,model,y):
    t=y["service"]
    x=y["injected_indices"]
    full=row["arms"]["incident"]
    ids,rows=model.encode(full)
    removed=model.scores([r for i,r in enumerate(rows) if i not in x])
    # Check against a fresh pass after dropping exactly the affected traces.
    require(model.scores(model.encode([u for i,u in enumerate(full) if i not in x])[1])==removed,
            "deleted primary rows")
    return dict(id=row["id"],interventions=len(x),without_affected=name(model,label(removed)),
                affected_ids=[ids[i] for i in x],removed_scores=removed,
                outcomes={arm:raw_effect(row["arms"][arm],t,x) for arm in ARMS})


def run(out):
    m=Model.read(WEIGHTS)
    truth=labels(DATA,"test")
    results=[]
    for row in stream("test"):
        results.append(paired(row,m,truth[row["id"]]))
        if len(results)%96==0:
            print("paired",len(results),flush=True)
    require(len(results)==768,"capture size")
    write(out,results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path(".work/run3/interventions.json"))
    run(p.parse_args().out)
