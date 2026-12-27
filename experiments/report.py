"""Aggregate the exact archived incident pairs. Do not treat masks as samples."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics as st

import numpy as np

from .freeze import verify
from .io import labels,read,sha,write
from .native import MODES
from .receipts import archived


def wilson(x,n):
    z=1.959963984540054
    p=x/n
    mid=(p+z*z/(2*n))/(1+z*z/n)
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [round(max(0,mid-half),6),round(min(1,mid+half),6)]


def difference(a,b,field):
    # Resample balanced 24-incident blocks within workload, retaining the pairs.
    x=np.array([int(u[field])-int(v[field]) for u,v in zip(a,b)])
    rng=np.random.default_rng(5813)
    if len(x)!=384:
        raise ValueError("block bootstrap requires 384 aligned records")
    halves=x.reshape(2,8,24).mean(axis=2)
    sample=rng.integers(0,8,size=(2,10000,8))
    draws=(halves[0][sample[0]].mean(axis=1)+halves[1][sample[1]].mean(axis=1))/2
    return {"wins":int(sum(x>0)),"losses":int(sum(x<0)),"delta_pp":round(float(100*x.mean()),4),
            "ci_pp":[round(float(z)*100,4) for z in np.quantile(draws,[.025,.975])]}


def micros(samples):
    a=sorted(samples)
    return {"p50":round(st.median(a)/1000,3),"p95":round(a[math.ceil(.95*len(a))-1]/1000,3)}


def accuracy(seq):
    n=len(seq)
    result={k:sum(x[k] for x in seq) for k in ("correct","stable_correct","stable_wrong","empty")}
    result.update(n=n,unresolved=sum(r["status"]=="unresolved" for r in seq),
                  single=sum(r["depth"]==1 for r in seq),pair=sum(r["depth"]==2 for r in seq))
    for f in ("correct","stable_correct"):
        result[f+"_rate"]=round(result[f]/n,6)
        result[f+"_ci"]=wilson(result[f],n)
    if result["stable_correct"]+result["stable_wrong"]+result["single"]+result["pair"]+result["unresolved"]!=n:
        raise AssertionError("status counts do not close")
    return result


def verification(seq):
    times={mode:micros([r["native_ns"][mode] for r in seq]) for mode in MODES}
    times["portable"]=micros([r["solver_ns"] for r in seq])
    return {"us":times,"hard":sum(r["work"]["dp_rivals"]>0 for r in seq),
            "transitions":sum(r["work"]["transitions"] for r in seq),
            "merges":sum(r["work"]["merges"] for r in seq)}


def summarize(cases):
    denominators=sum(r["size"] for r in cases),sum(r["injected"] for r in cases),sum(r["worlds"] for r in cases)
    n=len(cases)
    methods={}
    for name in cases[0]["methods"]:
        seq=[r["methods"][name] for r in cases]
        stats=accuracy(seq)
        size=sum(x["bytes"] for x in seq)
        captured=sum(x["injected_retained"] for x in seq)
        changed=sum(x["changed_worlds"] for x in seq)
        stats.update(bytes=size,byte_rate=round(size/denominators[0],7),traces=sum(x["n"] for x in seq),
                     captured=captured,capture_rate=round(captured/denominators[1],6),changed_worlds=changed,
                     changed_rate=round(changed/denominators[2],7),
                     any_change=sum(x["changed_worlds"]>0 for x in seq),verification=verification(seq),
                     select_us=micros([x["select_ns"] for x in seq]),
                     encode_us=micros([x["encode_ns"] for x in seq]),
                     downstream_us=micros([x["encode_ns"]+x["solver_ns"] for x in seq]),
                     replay_us=micros([x["select_ns"]+x["encode_ns"]+x["solver_ns"] for x in seq]))
        methods[name]=stats
    return {"n":n,"bytes":denominators[0],"injected":denominators[1],"worlds":denominators[2],"policies":methods}


def training(records):
    data={}
    for name in ("joint","matched","best_erm"):
        seq=[r["ablations"][name] for r in records]
        stats=accuracy(seq)
        stats["verification"]=verification(seq)
        stats["rank"]=seq[0]["rank"]
        depth={}
        for k in ("1","2","4","8"):
            pairs=[(x["correct"],x["budget_profile"][k]) for x in seq]
            depth[k]=dict(stable_correct=sum(ok and b["status"]=="stable" for ok,b in pairs),
                          stable_wrong=sum(not ok and b["status"]=="stable" for ok,b in pairs),
                          unresolved=sum(b["status"]=="unresolved" for ok,b in pairs),
                          hard=sum(b["dp_rivals"]>0 for ok,b in pairs),
                          merges=sum(b["merges"] for ok,b in pairs),
                          transitions=sum(b["transitions"] for ok,b in pairs))
        stats["depth"]=depth
        data[name]=stats
    return data


def aggregate(folder,output):
    verify()
    records=list(archived(folder,"cases"))
    challenges=list(archived(folder,"checks"))
    orders=list(archived(folder,"unisage"))
    truth=labels("data","test")
    model=read("weights/joint.json")
    if not len(records)==len(challenges)==len(orders)==len(truth)==384:
        raise ValueError("need all aligned cases")
    expected=read("data/test.capture.json")["raw_sha256"]
    for i,(r,h,u) in enumerate(zip(records,challenges,orders)):
        key=f"test-{i:04d}"
        if r["id"]!=key or h["id"]!=key or u["id"]!=key:
            raise ValueError("misaligned pair "+key)
        if r["data"]!=expected or h["telemetry"]!=expected or u["input"]!=expected:
            raise ValueError("stale raw stream "+key)
        if r["evaluator"]!=sha("experiments/evaluate.py") or u["adapter"]!=sha("experiments/unisage.py"):
            raise ValueError("source drift "+key)
        sage={k:v for k,v in u.items() if k!="id"}
        if r["unisage"]!=hashlib.sha256((json.dumps(sage,sort_keys=True,indent=2)+"\n").encode()).hexdigest():
            raise AssertionError("sampler digest mismatch")
        if len(r["methods"])!=21 or r["truth"]!=truth[key]["service"] or r["shift"]!=(i>=192):
            raise ValueError("label/order mismatch")
        full=r["methods"]["full"]
        if h["proof"]["diagnosis"]!=model["services"][full["winner"]] or h["proof"]["status"]!=full["status"]:
            raise AssertionError("challenge disagreement")
        if full["bytes"]!=r["size"] or full["n"]!=48:
            raise AssertionError("full size")
        for name,entry in r["methods"].items():
            if len(set(entry["kept"]))!=entry["n"] or not set(entry["kept"])<=set(range(48)):
                raise ValueError("invalid retained set")
            if entry["cap"] is not None and entry["bytes"]>entry["cap"]:
                raise ValueError("overspent")
            if entry["correct"]!=(bool(entry["kept"]) and model["services"][entry["winner"]]==r["truth"]):
                raise ValueError("incorrect labeling")
            if entry["stable_wrong"]!=(not entry["correct"] and entry["status"]=="stable"):
                raise ValueError("wrong stable accounting")
            if name in ("all_scores","projection","mw_equal") and (entry["changed_worlds"] or
                    any(entry[f]!=full[f] for f in ("correct","depth","status"))):
                raise AssertionError("retention loss")
    summary=summarize(records)
    summary["by_traffic"]={key:summarize(records[sl]) for key,sl in
                            [("ordinary",slice(0,192)),("shift",slice(192,None))]}
    summary["by_fault"]={kind:accuracy([r["methods"]["full"] for r in records if r["fault"]==kind])
                         for kind in sorted(set(r["fault"] for r in records))}
    summary["training"]=training(records)
    methods=summary["policies"]
    summary["faults_by_service"]={s:accuracy([r["methods"]["full"] for r in records if r["truth"]==s])
                                   for s in model["services"]}
    summary["stable_errors"]=[x["id"] for x in records if x["methods"]["full"]["stable_wrong"]]
    summary["challenge_cost_us"]={k:micros([r[k] for r in challenges]) for k in ("fresh_ns","check_ns","audit_ns")}
    summary["unisage_no_signal"]=sum(x["detail"]["fallback"] for x in orders)
    paired={}
    for source,a,b in ([("methods","projection",name+"_equal") for name in ("uniform","tail","unisage")]+
             [("methods","mw_20",name+"_20") for name in ("uniform","tail","unisage")]+
             [("ablations","joint",k) for k in ("matched","best_erm")]):
        paired[a+" vs "+b]={f:difference([x[source][a] for x in records],[x[source][b] for x in records],f)
                              for f in ("correct","stable_correct")}
    summary["paired"]=paired
    output.mkdir(exist_ok=True,parents=True)
    write(output/"summary.json",summary)
    with (output/"policies.csv").open("w",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["policy","correct","stable_correct","stable_wrong","unresolved","traces","bytes",
                         "byte_percent","injected_retained","changed_worlds","select_us_p50","encode_us_p50","portable_us_p50",
                         *[k+"_us_p50" for k in MODES]])
        for name,d in methods.items():
            us=d["verification"]["us"]
            writer.writerow([name,d["correct"],d["stable_correct"],d["stable_wrong"],d["unresolved"],d["traces"],d["bytes"],
                             round(d["byte_rate"]*100,3),d["captured"],d["changed_worlds"],d["select_us"]["p50"],
                             d["encode_us"]["p50"],us["portable"]["p50"],*[us[k]["p50"] for k in MODES]])
    with (output/"incidents.csv").open("w",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["incident","traffic","injected","fault","diagnosis","correct","status","minimum","pair_flips",
                         "bytes","archive_bytes","traces","archive_traces","archive_changed_worlds"])
        for row,test in zip(records,challenges):
            p=row["methods"]["projection"]
            full=row["methods"]["full"]
            writer.writerow([row["id"],"shift" if row["shift"] else "ordinary",row["truth"],row["fault"],
                             model["services"][full["winner"]],int(full["correct"]),full["status"],full["depth"] or "",
                             len(test["pair_flips"]),full["bytes"],p["bytes"],full["n"],p["n"],p["changed_worlds"]])
    print("verified",len(records),"cases",len(methods),"policies",summary["bytes"],"bytes")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--receipts",type=Path,default=Path("results"))
    ap.add_argument("--out",type=Path,default=Path("results"))
    opt=ap.parse_args()
    aggregate(opt.receipts,opt.out)
