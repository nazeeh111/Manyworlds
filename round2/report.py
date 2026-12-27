"""Aggregate paired incident counts, charged bytes and frozen kernel timings."""
import argparse
from collections import Counter
import csv
import math
from pathlib import Path
import statistics

from experiments.io import labels, read, sha, write
from manyworlds.model import canonical
from .challenge import DATA
from .native import MODES
from .records import (DEST, EXPECTED, METHODS, archived, challenge, ensure,
                      smt_summary, trial_check)


def intervals(samples):
    """Wilson score interval for a window proportion, in percentage points."""
    n=len(samples)
    x=sum(samples)/n
    z=1.959963984540054
    center=x+z*z/(2*n)
    delta=z*math.sqrt(x*(1-x)/n+z*z/(4*n*n))
    return [round(max(0,min(100,100*p/(1+z*z/n))),4) for p in (center-delta,center+delta)]


def paired(left,right):
    """Nominal paired large-sample interval and exact two-sided sign test."""
    differences=[int(a)-int(b) for a,b in zip(left,right,strict=True)]
    win=differences.count(1)
    loss=differences.count(-1)
    pairs=win+loss
    n=len(differences)
    point=statistics.mean(differences)
    se=statistics.stdev(differences)/math.sqrt(n)
    p=min(1.,2*sum(math.comb(pairs,j) for j in range(min(win,loss)+1))/(2**pairs))
    return dict(n=n,win=win,loss=loss,tie=n-pairs,delta_pp=round(point*100,4),
                ci95_pp=[round(100*(point+k*se),4) for k in (-1.959963984540054,1.959963984540054)],
                p_exact=float(f"{p:.8g}"))


def times(ns):
    xs=sorted(ns)
    return dict(p50=round(statistics.median(xs)/1000,4),p95=round(xs[math.ceil(.95*len(xs))-1]/1000,4),
                mean=round(statistics.mean(xs)/1000,4))


def method(trials,policy):
    items=[x["methods"][policy] for x in trials]
    count=len(items)
    total_price=sum(a["bytes"] for a in trials)
    size=sum(x["bytes"] for x in items)
    sums={k:sum(x[k] for x in items) for k in ("correct","stable_correct","stable_wrong","injected_kept")}
    cost={k:times(x["kernels_ns"][k] for x in items) for k in MODES}
    cost.update(encode=times(x["encode_ns"] for x in items),
                select=times(x["selection_ns"] for x in items),
                portable=times(x["portable_ns"] for x in items),
                replay=times(x["encode_ns"]+x["kernels_ns"]["bounded_branch"] for x in items),
                total=times(x["selection_ns"]+x["encode_ns"]+x["kernels_ns"]["bounded_branch"] for x in items))
    diff=list(map(sum,zip(*(x["disagreements"] for x in items))))
    return dict(**sums,n=count,accuracy=round(100*sums["correct"]/count,4),
                accuracy_ci95=intervals([x["correct"] for x in items]),
                stable_correct_ci95=intervals([x["stable_correct"] for x in items]),
                one=sum(x["depth"]==1 for x in items),two=sum(x["depth"]==2 for x in items),
                unresolved=sum(x["depth"] not in (1,2,3) for x in items),
                empty=sum(not x["keep"] for x in items),no_evidence=sum(not x["positive"] for x in items),
                bytes=size,percent=round(100*size/total_price,5),traces=sum(len(x["keep"]) for x in items),
                captured_percent=round(100*sums["injected_kept"]/sum(x["injected"] for x in trials),4),
                changed_by_depth=diff,changed_worlds=sum(diff),identical_windows=sum(not any(x["disagreements"]) for x in items),
                certified=dict(Counter(str(x["extra"].get("certified_through","n/a")) for x in items)),
                us=cost)


def baseline(trials):
    baseline={}
    ref=[x["methods"]["full"] for x in trials]
    for family in ("v1","pooled","erm","joint"):
        items=ref if family=="joint" else [x["models"][family] for x in trials]
        out={k:sum(x[k] for x in items) for k in ("correct","stable_wrong","stable_correct")}
        out.update(accuracy=round(100*out["correct"]/len(items),4),
                   joint_minus_this=paired([x["correct"] for x in ref],[x["correct"] for x in items]),
                   stable_difference=paired([x["stable_correct"] for x in ref],[x["stable_correct"] for x in items]),
                   portable_us=times(x["portable_ns"] for x in items))
        if family=="v1":
            out.update(projection_bytes=sum(x["projection_bytes"] for x in items),
                       unresolved=sum(x["status"]=="unresolved" for x in items),
                       searches=sum(x["work"]["dp_rivals"]>0 for x in items))
        else:
            out.update(searches=sum(x["work"]["path"]=="search" for x in items),
                       states=sum(x["work"]["states"] for x in items),
                       rejoins=sum(x["work"]["rejoins"] for x in items),
                       bounded_branch_us=times(x["kernels_ns"]["bounded_branch"] for x in items))
        baseline[family]=out
    return baseline


def group(trials):
    methods={name:method(trials,name) for name in METHODS}
    deltas={}
    for suffix in ("20","10","30","equal"):
        mine="archive" if suffix=="equal" else "mw_"+suffix
        for other in ("tail","uniform","unisage"):
            other=other+"_"+suffix
            deltas[mine+"__"+other]=paired([x["methods"][mine]["correct"] for x in trials],
                                               [x["methods"][other]["correct"] for x in trials])
    errors=[x["id"] for x in trials if x["methods"]["full"]["stable_wrong"]]
    return dict(n=len(trials),methods=methods,models=baseline(trials),differences=deltas,
                full_stable_errors=errors,input_bytes=sum(x["bytes"] for x in trials))


def aggregate(dest):
    y=labels(DATA,"test")
    checks=list(archived(dest,"checks"))
    trials=list(archived(dest,"trials"))
    census=challenge(checks,y)
    ensure(census==read(dest/"challenge.json"),"challenge digest or counts changed")
    solver=smt_summary(checks,archived(dest,"smt"))
    collector=read(dest/"collector.json")
    fallback=trial_check(trials,checks,archived(dest,"sage"),y,collector)
    combined=group(trials)
    methods=combined["methods"]
    ensure(combined["n"]==EXPECTED and
           combined["input_bytes"]==read(dest/"validation.json")["splits"]["test"]["bytes"] and
           methods["archive"]["bytes"]==census["archive_bytes"] and methods["archive"]["traces"]==census["retained"] and
           methods["full"]["correct"]==census["correct"] and combined["full_stable_errors"]==census["stable_error_cases"]
           and methods["collector"]["traces"]==collector["totals"]["traces"],"census differs")
    strata={name:group([a for a in trials if a["stratum"]==name]) for name in ("ordinary","shift","overlap","loss")}
    costs={k:times(item["time_ns"][k] for item in checks) for k in checks[0]["time_ns"]}
    limits=[(x["methods"]["archive"]["bytes"]/x["bytes"]) for x in trials]
    sizes=[len(canonical(x["receipt"])) for x in checks]
    arch=dict(receipt_bytes=sum(sizes),largest_receipt_bytes=max(sizes),
              median_receipt_bytes=statistics.median(sizes),
              median_retained_pct=round(statistics.median(limits)*100,4),
              max_retained_pct=round(max(limits)*100,4),
              fit_10=sum(v<=.1 for v in limits),fit_20=sum(v<=.2 for v in limits),
              fit_30=sum(v<=.3 for v in limits))
    return dict(format="manyworlds-results/2",**combined,by_stratum=strata,archive=arch,
                smt=solver,challenge_us=costs,unisage_fallback=fallback,
                freeze=sha(DATA/"freeze.json"),capture=sha(DATA/"test.jsonl.gz"),
                model=sha("v2/weights/joint.json"),budget=2)


def emit(report,dest):
    write(dest/"summary.json",report)
    with (dest/"policies.csv").open("w",newline="") as f:
        csvout=csv.writer(f,lineterminator="\n")
        metrics=("n","correct","accuracy","stable_correct","stable_wrong","one","two","unresolved",
                 "empty","no_evidence","bytes","percent","traces","changed_worlds","captured_percent")
        t=(*MODES,"encode","select","portable","replay","total")
        csvout.writerow(["stratum","method",*metrics,*[x+"_median_us" for x in t]])
        for name,grouping in [("all",report),*report["by_stratum"].items()]:
            for key in METHODS:
                item=grouping["methods"][key]
                csvout.writerow([name,key,*[item[k] for k in metrics],*[item["us"][k]["p50"] for k in t]])


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=DEST)
    args=ap.parse_args()
    report=aggregate(args.out)
    emit(report,args.out)
    print("verified",report["n"],"windows",report["smt"],flush=True)
    for policy in ("full","archive","mw_20","unisage_20","tail_20"):
        x=report["methods"][policy]
        print(policy,x["correct"],x["bytes"],x["stable_correct"],x["stable_wrong"])
