"""Exploratory loss-dependence study. The 960 inputs are public regression data."""
import argparse
from fractions import Fraction
from pathlib import Path
import statistics
from time import thread_time_ns as cpu

import check_dependence
from experiments.io import read,sha,stream,labels,write
from manyworlds.model import digest,require
from manyworlds.v3 import Model,spectrum,label
from manyworlds.v3.count import probability
from manyworlds.v3.dependence import bounds
from round2.report import times
from .trial import RUN,FOLDER,WEIGHTS
from .report import DEST,persist,archived

P=Fraction(19,100)


def tag():
    return dict(code=sha(__file__),model=sha(WEIGHTS),input=sha(FOLDER/"test.jsonl.gz"),
                solver=sha("manyworlds/v3/dependence.py"),checker=sha("check_dependence.py"))


def run(root,start,step):
    require(0<=start<step,"step")
    folder=root/"dependence"
    folder.mkdir(exist_ok=True,parents=True)
    stamp=tag()
    spec=read(WEIGHTS)
    m=Model.from_dict(spec)
    for i,(key,obs) in enumerate(stream(FOLDER,"test")):
        if i%step!=start:
            continue
        dest=folder/(key+".json")
        if dest.exists():
            q=read(dest)
            require(q["stamp"]==stamp and q["id"]==key,"incompatible restart")
            continue
        rows=m.encode(obs)[1]
        source=digest(obs)
        who=label(m.scores(rows))
        t=cpu()
        cert=bounds(m,rows,source,P)
        elapsed=cpu()-t
        r=dict(id=key,stamp=stamp,certificate=cert,solve_ns=elapsed)
        if cert["status"]=="complete":
            t=cpu()
            receipt=check_dependence.verify(spec,obs,cert,P)
            dt=cpu()-t
            counts=spectrum(m,rows)["counts"]
            iid=1-probability(counts[who],P)
            require(Fraction(receipt["lower"]["rate"])<=iid<=Fraction(receipt["upper"]["rate"]),"independent law")
            r.update(check_ns=dt,independent=str(iid),check=receipt)
        part=dest.with_suffix(".partial")
        write(part,r)
        part.replace(dest)
        if (i-start)%(24*step)==0:
            print(key,cert["status"],elapsed,flush=True)


def summarize(dest,raw=False):
    spec=read(WEIGHTS)
    truth=labels(FOLDER,"test")
    stamp=tag()
    cases=[]
    empty=[]
    checked=[]
    source=stream(FOLDER,"test") if raw else None
    for rec,a,g in zip(*(archived(dest,k) for k in ("dependence","diagnosis","outages")),strict=True):
        key=rec["id"]
        cert=rec["certificate"]
        if raw:
            k,obs=next(source)
            require(k==key and digest(obs)==cert["source"],"raw order")
        require(rec["stamp"]==stamp and cert["source"]==a["result"]["proof"]["incident"]
                and cert["loss"]==str(P) and cert["model"]==a["result"]["proof"]["model"],"bound inputs")
        if cert["status"]!="complete":
            empty.append(key)
            continue
        if raw:
            require(rec["check"]==check_dependence.verify(spec,obs,cert,P),"invalid certificate")
        w=spec["services"].index(a["result"]["label"])
        iid=1-Fraction(g["probabilities"]["independent"][w])
        lo,hi=[Fraction(cert[k]["rate"]) for k in ("lower","upper")]
        require(str(iid)==rec["independent"] and lo<=iid<=hi and rec["check"]["valid"],"interval or law")
        checked.append(rec)
        if truth[key]["service"]:
            cases.append((key,lo,iid,hi,a["result"]["stable"],a["result"]["label"]==truth[key]["service"]))
    def stats(rows):
        if not rows:
            return {"n":0}
        def pct(v):
            return round(float(100*v),7)
        return dict(n=len(rows),**{k:pct(statistics.mean(x[i] for x in rows)) for i,k in enumerate(
                    ("lower","independent","upper"),1)},
                    median_width_pp=pct(statistics.median(x[3]-x[1] for x in rows)),
                    maximum_width_id=max(rows,key=lambda x:x[3]-x[1])[0],
                    over_half=sum(x[3]>Fraction(1,2) for x in rows),
                    minimal_lower=sum(x[1]==P**48 for x in rows))
    return dict(law=str(P),unresolved=empty,verified=len(checked),incidents=stats(cases),
                stable=stats([x for x in cases if x[4]]),unstable=stats([x for x in cases if not x[4]]),
                stable_correct=stats([x for x in cases if x[4] and x[5]]),
                stable_wrong=stats([x for x in cases if x[4] and not x[5]]),
                max_atoms=max(len(r["certificate"][side]["atoms"]) for r in checked for side in ("lower","upper")),
                max_pivots=max(r["certificate"][side]["pivots"] for r in checked for side in ("lower","upper")),
                solve_us=times(x["solve_ns"] for x in checked),check_us=times(x["check_ns"] for x in checked))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("run","summarize","verify"))
    p.add_argument("--run",type=Path,default=RUN)
    p.add_argument("--dest",type=Path,default=DEST)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    a=p.parse_args()
    if a.mode=="run":
        run(a.run,a.start,a.step)
    elif a.mode=="summarize":
        persist(a.run,a.dest,"dependence")
        result=summarize(a.dest)
        write(a.dest/"dependence.json",result)
        print(result)
    else:
        result=summarize(a.dest,True)
        require(result==read(a.dest/"dependence.json"),"aggregation mismatch")
        print(result)
