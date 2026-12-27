"""Run the v2 deletion semantics on trace-level Nezha feature tables.

This study uses separate calibration and a small learned readout. It also
reports the frozen Relay vote table via a fixed, label-free input mapping.
"""
import argparse
from collections import Counter
from pathlib import Path

from experiments.io import read, sha, write
from manyworlds.model import index, winner
from manyworlds.v2.audit import solve
from manyworlds.v2.model import Model
from .nezha_features import FIELDS, load

MODEL=Path("v2/weights/transfer.json")
RELAY=Path("v2/weights/joint.json")
RANK=5
BASIS=("local","inbound","elapsed","short","fewer_children","more_children",
       "fewer_logs","more_logs","warning","error","alarm_and_structure",
       "edge_local_min","local_raw","inbound_raw","has_incoming","rare")
METHODS=("inclusive","edge","local_edge","calibrated","relay","adapted")


def inputs(x,floor):
    if len(x)!=len(FIELDS) or len(floor)!=len(x):
        raise ValueError("invalid timing features")
    residual=[max(a-b,0) for a,b in zip(x,floor)]
    alarm=[16*y for y in residual[8:10]]
    behavior=max(*residual[4:8],*alarm)
    basis=(*residual[:8],*alarm,min(max(alarm),max(residual[4:8])),
           min(residual[0],residual[1]),x[0],x[1],16*x[10],16*x[13])
    channel=winner([residual[0],residual[1],behavior])
    return channel,basis


def adapt(weights,basis):
    point=weights["intercept"]+sum(v*b for v,b in zip(weights["coefficients"],basis,strict=True))
    return min(4095,max(0,point))


def relay_codes(row,floors):
    cells={}
    for host,*v in row:
        residual=[max(0,a-b) for a,b in zip(v,floors[host])]
        # Transfer the relative timing axis (2.8 bins per doubling).
        level=min(23,4+28*max(residual[:2])//80)
        severity=2 if residual[9] else int(bool(residual[8]))
        cells[host]=(level,severity)
    result={}
    for host,(level,severity) in cells.items():
        peer=max((a for s,(a,_) in cells.items() if s!=host),default=0)
        trouble=int(any(k for s,(_,k) in cells.items() if s!=host))
        result[host]=index(level,peer//3,0,severity,trouble,0)
    return result


def encode(case,method,weights,relay):
    width=3 if method in ("adapted","relay") else 1
    names=tuple(case["services"])
    rows=[]
    for row in case["rows"]:
        ballots=[0]*(len(names)*width)
        if method=="relay":
            for c,code in relay_codes(row,case["floors"]).items():
                ballots[3*c:3*c+3]=relay.table[code]
        else:
            for c,*v in row:
                if method=="inclusive":
                    ballots[c]=v[2]
                elif method=="edge":
                    ballots[c]=v[1]
                elif method=="local_edge":
                    ballots[c]=max(v[:2])
                else:
                    h,b=inputs(v,case["floors"][c])
                    if method=="adapted":
                        ballots[c*3+h]=adapt(weights,b)
                    elif method=="calibrated":
                        ballots[c]=max(b[:2])
                    else:
                        raise ValueError("unknown method")
        rows.append(tuple(ballots))
    model=Model(names,RANK,width,{},(),"external")
    return model,rows


def score(case,method,model,rows):
    out=solve(model,rows)
    s=out["scores"]
    who=model.services[out["winner"]]
    supported=max(s)>0
    ok=supported and who==case["truth"]
    stable=out["status"]=="stable"
    order=sorted(range(len(s)),key=lambda j:(-s[j],j))
    top=[model.services[j] for j in order[:3] if s[j]>0]
    # Every future winner's score is preserved by this prefix archive.
    # This archive has a fidelity guarantee but makes no byte-minimum claim.
    chosen=set()
    for c in range(len(model.services)*model.width):
        active=sorted((i for i,r in enumerate(rows) if r[c]),key=lambda i:-rows[i][c])
        chosen.update(active[:model.rank+2])
    saved=[r for i,r in enumerate(rows) if i in chosen]
    sub=solve(model,saved)
    if (out["status"],out["scores"],out["certified_through"])!=(sub["status"],sub["scores"],sub["certified_through"]):
        raise AssertionError("projection verification")
    if out["removed"]:
        leftover=[r for i,r in enumerate(rows) if i not in out["removed"]]
        if winner(model.scores(leftover))==out["winner"]:
            raise AssertionError("unreproducible transfer witness")
    record=dict(label=who,supported=supported,correct=ok,top3=case["truth"] in top,
                stable_correct=ok and stable,stable_wrong=not ok and stable,status=out["status"],
                safe=out["certified_through"],bytes=sum(case["bytes"][i] for i in chosen),
                work=out["work"])
    if method=="adapted":
        record.update(scores=s,deleted=out["removed"],keep=sorted(chosen))
    return record


def trial(cases,weights):
    relay=Model.read(RELAY)
    if tuple(weights["basis"])!=BASIS or weights["rank"]!=RANK:
        raise ValueError("wrong transfer readout")
    records=[]
    for case in cases:
        models={}
        for method in METHODS:
            m,v=encode(case,method,weights,relay)
            models[method]=score(case,method,m,v)
        records.append(dict(id=case["id"],services=len(case["services"]),truth=case["truth"],
                            available=case["truth"] in case["services"],
                            stats=case["stats"],kind=case["kind"],bytes=sum(case["bytes"]),
                            traces=len(case["rows"]),models=models))
    return records


def summary(records):
    result={"windows":len(records),"bytes":sum(row["bytes"] for row in records),"methods":{}}
    stats=Counter()
    for row in records:
        stats.update(row["stats"])
    result["stats"]=dict(stats)
    for method in METHODS:
        group=[q["models"][method] for q in records]
        report={k:sum(x[k] for x in group) for k in ("correct","top3","stable_correct","stable_wrong",
                                                      "supported","bytes")}
        report.update(status=dict(Counter(x["status"] for x in group)))
        result["methods"][method]=report
    return result


def run(split,model_path=MODEL):
    cases=load(split)
    readout=read(model_path)
    results=trial(cases,readout)
    return dict(split=split,model=sha(model_path),relay=sha(RELAY),
                features=sha("v2/data/nezha-"+split+".json.gz"),all=summary(results),
                shop=summary([q for q in results if q["id"].startswith("2022")]),
                rail=summary([q for q in results if q["id"].startswith("2023")]),cases=results)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("split",choices=("early","later"))
    ap.add_argument("--out",type=Path,default=Path(".work/transfer.json"))
    a=ap.parse_args()
    result=run(a.split)
    write(a.out,result)
    print(result["all"])
