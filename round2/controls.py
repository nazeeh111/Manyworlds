"""Exploratory controls. These were not among the preregistered endpoints.

Use the same 180 microsecond-bin rule examined in the initial development
pilot, with exact integer units. The learned models are never refitted.
"""
import argparse
from collections import Counter
from pathlib import Path

from experiments.capture import SERVICES
from experiments.io import labels, stream, write
from manyworlds.model import parse, winner
from manyworlds.v2.audit import solve
from manyworlds.v2.model import Model
from .challenge import DATA
from .records import archived, DEST
from .report import paired


def views(obs):
    vectors=[]
    for x in obs:
        _,spans,logs=parse(x)
        peaks={s:(t//1000+1,e) for s,t,e in spans}
        levels=dict(logs)
        record=[]
        for name in SERVICES:
            t,failed=peaks.get(name,(0,False))
            h=2 if failed else int(bool(levels.get(name,0)))
            record.append((t,h))
        vectors.append(record)
    return vectors


def tally(records,k,channels):
    rows=[]
    for row in records:
        votes=[0]*(len(SERVICES)*channels)
        for i,(t,h) in enumerate(row):
            if h or t>=k:
                # 1 + min(0.2, t / 10000) in exact 1/10000 units.
                votes[channels*i+h%channels]=10000+min(2000,t)
        rows.append(tuple(votes))
    return rows


def answer(rows,truth,channels):
    # The Python order-statistic solver also works on arbitrary nonnegative
    # integers. These counters have no trained table and use all 48 votes.
    m=Model(SERVICES,len(rows),channels,{},(),"hand")
    d=solve(m,rows)
    ok=d["winner"]==truth and max(d["scores"])>0
    return dict(label=SERVICES[d["winner"]],correct=ok,stable_correct=ok and d["status"]=="stable",
                stable_wrong=not ok and d["status"]=="stable")


def run():
    sweep=Counter()
    dev=labels("data","dev")
    for key,obs in stream("data","dev"):
        records=views(obs)
        for k in (40,80,120,180,270,400):
            rows=tally(records,k,3)
            scores=[max(sum(col) for col in zip(*(r[3*i:3*i+3] for r in rows))) for i in range(len(SERVICES))]
            sweep[k]+=SERVICES[winner(scores)]==dev[key]["service"]
    print("original development pilot",sweep,flush=True)
    y=labels(DATA,"test")
    episodes=[]
    for i,((key,obs),q) in enumerate(zip(stream(DATA,"test"),archived(DEST,"checks"),strict=True)):
        if key!=q["id"]:
            raise ValueError("wrong incident")
        records=views(obs)
        route=[sum(row[j][0]>0 for row in records) for j in range(len(SERVICES))]
        truth=SERVICES.index(y[key]["service"])
        peak=[max(row[j][0] for row in records) for j in range(len(SERVICES))]
        p=q["proof"]
        item=dict(id=key,stratum=y[key]["stratum"],joint=p["diagnosis"]==y[key]["service"] and max(p["scores"])>0,
                  route=winner(route)==truth,peak=winner(peak)==truth,
                  counts=answer(tally(records,180,1),truth,1),
                  channels=answer(tally(records,180,3),truth,3))
        episodes.append(item)
        if i%96==0:
            print(key,flush=True)
    report={}
    for group in ("all","ordinary","shift","overlap","loss"):
        sample=[q for q in episodes if group in ("all",q["stratum"])]
        summary={k:sum(q[k] for q in sample) for k in ("joint","route","peak")}
        for method in ("counts","channels"):
            summary[method]={k:sum(q[method][k] for q in sample) for k in ("correct","stable_correct","stable_wrong")}
        summary["n"]=len(sample)
        summary["joint_minus_channels"]=paired([q["joint"] for q in sample],[q["channels"]["correct"] for q in sample])
        report[group]=summary
    return dict(status="exploratory",development={str(k):v for k,v in sweep.items()},summary=report,episodes=episodes)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path(".work/v2-controls.json"))
    args=ap.parse_args()
    report=run()
    write(args.out,report)
    print(report["summary"]["all"],flush=True)
