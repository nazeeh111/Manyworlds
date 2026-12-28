"""Learn two small gates and determine all score thresholds on calibration arms."""
import argparse
from math import exp
from pathlib import Path
import statistics

from experiments.io import read, labels, sha, write
from manyworlds.v3 import Model, label, spectrum
from manyworlds.v3.gate import NAMES,vector,values
from .capture import DATA,stream

WEIGHTS=Path("v3/weights/deployed.json")
GATE=Path("v3/weights/gate.json")


def fit(data,p):
    x=[a[:p] for a,b in data]
    mu=list(map(statistics.mean,zip(*x)))
    sd=[max(1e-6,statistics.pstdev(col)) for col in zip(*x)]
    z=[[1.]+[(v-m)/s for v,m,s in zip(row,mu,sd)] for row in x]
    weights=[0.]*(p+1)
    for _ in range(560):
        grad=[0.]*(p+1)
        for row,(_,target) in zip(z,data):
            logit=sum(a*b for a,b in zip(row,weights))
            error=1/(1+exp(-max(-50,min(50,logit))))-int(target)
            for i,v in enumerate(row):
                grad[i]+=error*v
        for i,g in enumerate(grad):
            weights[i]-=0.18*(g/len(z)+(0.016*weights[i] if i else 0.))
    return dict(offset=weights[0],mean=mu,beta=[v/s for v,s in zip(weights[1:],sd)])


def run(out):
    if out.exists():
        raise FileExistsError(out)
    model=Model.read(WEIGHTS)
    y=labels(DATA,"cal")
    sample=[]
    control=[]
    for record in stream("cal"):
        truth=y[record["id"]]
        for arm in ("incident","repair"):
            if arm=="repair" and truth["stratum"]=="overlap":
                continue
            obs=record["arms"][arm]
            _,rows=model.encode(obs)
            scores=model.scores(rows)
            counts=spectrum(model,rows)["counts"]
            x=vector(rows,scores,counts)
            sample.append((x,arm=="incident" and label(scores)==model.services.index(truth["service"])))
            if arm=="repair":
                control.append(x)
    if (len(sample),len(control))!=(336,144):
        raise ValueError("calibration cohort")
    fits={"local":fit(sample,6),"spectrum":fit(sample,len(NAMES))}
    # Strict inequality, including ties. No more than floor(n/10) controls pass.
    points=[values(x,fits) for x in control]
    thresholds={k:sorted((x[k] for x in points),reverse=True)[len(points)//10] for k in points[0]}
    manifest=read(DATA/"cal.capture.json")
    record=dict(format="manyworlds-gate/1",model=model.fingerprint,features=list(NAMES),
                calibration=manifest["raw_sha256"],source=sha(__file__),fits=fits,
                thresholds=thresholds,n=len(sample),controls=len(control))
    write(out,record)
    print("Triage fitted",out,sha(out),thresholds,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=GATE)
    run(parser.parse_args().out)
