"""Aggregate the independently frozen replication from immutable per-case records."""
import argparse
from collections import Counter
import csv
from fractions import Fraction
import gzip
import json
from math import comb
from pathlib import Path
from shutil import copyfile
import statistics

from experiments.io import labels,read,write,sha
from manyworlds.model import canonical,digest,require
from manyworlds.v3 import Model
from manyworlds.v3.gate import decisions
from round2.report import intervals,paired,times
from round3.capture import STRATA
from round3.timing import METHODS
from .trial import FOLDER,ROOT,GATE,WEIGHTS,RUN
from .acquire import WINDOWS
from . import replay

DEST=ROOT/"results"
GROUPS=("diagnosis","retention","outages","accelerate","solver","replay")
KEYS=[f"test-{i:04d}" for i in range(WINDOWS)]


def archived(dest,kind):
    with gzip.open(dest/(kind+".jsonl.gz"),"rt") as f:
        for key,line in zip(KEYS,f,strict=True):
            obj=json.loads(line)
            require(obj["id"]==key,"incorrect order or missing case")
            yield obj


def persist(folder,dest,kind):
    files=sorted((folder/kind).glob("test-*.json"))
    require([p.stem for p in files]==KEYS,"partial "+kind)
    path=dest/(kind+".jsonl.gz")
    if not path.exists():
        part=path.with_suffix(".partial")
        with part.open("wb") as f,gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0,compresslevel=6) as gz:
            for file in files:
                gz.write(canonical(read(file))+b"\n")
        part.replace(path)
    for obj,file in zip(archived(dest,kind),files,strict=True):
        require(obj==read(file),"repacking would change "+kind)
    print(kind,sha(path),path.stat().st_size,flush=True)


def scores(cases,chosen):
    original=[a["result"]["label"]==y["service"] for a,y in cases]
    metrics={}
    for name in cases[0][0]["models"]:
        rows=[(a["models"][name],y) for a,y in cases]
        ok=[m["label"]==y["service"] for m,y in rows]
        metrics[name]=dict(n=len(rows),correct=sum(ok),ci95=intervals(ok),
            stable_correct=sum(m["stable"] and m["label"]==y["service"] for m,y in rows),
            stable_wrong=sum(m["stable"] and m["label"]!=y["service"] for m,y in rows),
            unsupported=sum(m["label"] is None for m,y in rows),paired=paired(original,ok))
        if "count_ns" in rows[0][0]:
            metrics[name].update(count_us=times(m["count_ns"] for m,y in rows),
                                active=sum(m["active"] for m,y in rows))
    return dict(n=len(cases),selected=chosen,models=metrics)


def gate_report(cases,controls):
    result={}
    for gate in cases[0][0]["result"]["gate"]:
        calls=[(x["result"],y) for x,y in cases if x["result"]["gate"][gate]]
        ok=[r["label"]==y["service"] for r,y in calls]
        false_calls=[r["result"]["gate"][gate] for r,y in controls]
        difference=sum(r["stable"] and r["label"]!=y["service"] for r,y in calls)
        result[gate]=dict(accepted=len(calls),correct=sum(ok),wrong=len(calls)-sum(ok),stable_wrong=difference,
                          control_calls=sum(false_calls),controls=len(controls),control_ci95=intervals(false_calls),
                          abstained=len(cases)-len(calls),precision_ci95=intervals(ok) if ok else None)
    return result


def policy_report(records,truth,extra):
    total=sum(r["methods"]["full"]["bytes"] for r in records)
    injected=sum(len(truth[r["id"]]["injected_indices"]) for r in records)
    result={}
    for key in records[0]["methods"]:
        rows=[(r["methods"][key],r["methods"]["full"],truth[r["id"]]["service"]) for r in records]
        logged=[x["label"]==target for x,b,target in rows]
        stable_correct=sum(x["stable"] and x["label"]==t for x,b,t in rows)
        stable_wrong=sum(x["stable"] and x["label"]!=t for x,b,t in rows)
        qty=sum(x["bytes"] for x,b,t in rows)
        keep=sum(x["injected_kept"] for x,b,t in rows)
        timing={k:times(x["times_ns"][k] for x,b,t in rows) for k in METHODS}
        timing.update(select=times(x["select_ns"] for x,b,t in rows),verify=times(x["verify_ns"] for x,b,t in rows))
        checks=[extra[r["id"]][key] for r in records]
        timing.update(decode=times(c["decode_ns"] for c in checks),
                      read=times(c["decode_ns"]+c["verify_ns"] for c in checks),
                      total=times(c["decode_ns"]+c["verify_ns"]+row[0]["select_ns"]
                                  for c,row in zip(checks,rows,strict=True)))
        raw_correct=[c["raw_label"]==row[2] for c,row in zip(checks,rows,strict=True)]
        result[key]=dict(n=len(rows),correct=sum(logged),stable_correct=stable_correct,
                         stable_wrong=stable_wrong,unsupported=sum(x["label"] is None for x,b,t in rows),
                         raw_only_correct=sum(raw_correct),
                         raw_only_stable_wrong=sum(c["raw_stable"] and not ok for c,ok in zip(checks,raw_correct,strict=True)),
                         raw_only_unsupported=sum(c["raw_label"] is None for c in checks),
                         raw_inferences=sum(c["masks"] for c in checks),
                         new_stable_wrong=sum(x["stable"] and x["label"]!=t and
                                              (not b["stable"] or b["label"]==t) for x,b,t in rows),
                         bytes=qty,raw_bytes=sum(x["raw_bytes"] for x,b,t in rows),
                         share=round(100*qty/total,6),traces=sum(len(x["keep"]) for x,b,t in rows),
                         changes=sum(sum(x["changes"]) for x,b,t in rows),
                         raw_changes=sum(sum(x["raw_changes"]) for x,b,t in rows),
                         agreement=sum(not any(x["changes"]) for x,b,t in rows),
                         optimal=sum(x["optimal"] is True for x,b,t in rows),
                         injected_kept=keep,injected_total=injected,recall=round(100*keep/injected,5),
                         windows_hit=sum(bool(x["injected_kept"]) for x,b,t in rows),
                         full_minus_policy=paired([b["label"]==t for x,b,t in rows],logged),time_us=timing)
    return result


def grouped(triples,names):
    values={}
    for g in ("independent","route","batch","both"):
        flip=[]
        correct=[]
        abstain=[]
        for group,a,y in triples:
            p=[Fraction(value) for value in group["probabilities"][g]]
            require(sum(p)==1 and len(p)==7,"invalid law")
            label=a["result"]["label"]
            w=names.index(label) if label is not None else -1
            flip.append(1-p[w])
            correct.append(p[names.index(y["service"])])
            abstain.append(p[-1])
        values[g]=(flip,correct,abstain)
    def pct(vals):
        return round(100*float(statistics.mean(vals)),6)
    base=values["independent"][0]
    stats={}
    for g,(flip,correct,unsupported) in values.items():
        delta=[x-y for x,y in zip(flip,base)]
        stats[g]=dict(flip=pct(flip),correct=pct(correct),unsupported=pct(unsupported),
                      delta_pp=pct(delta),min_pp=round(float(min(delta))*100,6),
                      max_pp=round(float(max(delta))*100,6),worse=sum(t>0 for t in delta),
                      better=sum(t<0 for t in delta),same=sum(t==0 for t in delta))
    gap=[abs(x-y) for x,y in zip(base,values["both"][0])]
    extreme=triples[gap.index(max(gap))][1]["id"]
    single=[]
    for group,a,y in triples:
        if a["result"]["stable"] and any(p and len(p)==1 for p in group["paths"]):
            single.append(a["id"])
    return dict(laws=stats,largest_gap=extreme,one_group_flips_stable=single,
                stable=sum(a["result"]["stable"] for g,a,y in triples),
                nodes_median=statistics.median(g["nodes"] for g,a,y in triples),
                nodes_max=max(g["nodes"] for g,a,y in triples),
                map_bytes=sum(g["map_bytes"] for g,a,y in triples),
                compile_us=times(g["compile_ns"] for g,a,y in triples),
                brute_and_check_us=times(g["enumerate_ns"] for g,a,y in triples))


def curve(cases,names):
    result=[]
    for k in range(49):
        hit=same=none=0
        for a,y in cases:
            r=a["result"]
            counts=r["counts"]
            i=names.index(r["label"]) if r["label"] else -1
            hit+=counts[names.index(y["service"])][k]
            same+=counts[i][k]
            none+=counts[-1][k]
        result.append(dict(deleted=k,total=len(cases)*comb(48,k),correct=hit,unchanged=same,unsupported=none))
    return result


def report(dest):
    truth=labels(FOLDER,"test")
    chosen=read(ROOT/"weights/selection.json")["selected"]
    gate=read(GATE)
    model=Model.read(WEIGHTS)
    names=list(model.services)
    fixed=read(dest/"collector.json")
    validation=read(FOLDER/"validation.json")
    data,controls,grouped_rows,sampled,acc=[],[],[],[],[]
    candidate=set(read(ROOT/"weights/selection.json")["development"])|{"first","v2"}
    solver=Counter()
    versions=set()
    selected={}
    failures=[]
    unique=[]
    none_pairs=[]
    totals=Counter()
    extra={}
    for a,r,g,fast,z,again in zip(*(archived(dest,k) for k in GROUPS),strict=True):
        key=a["id"]
        y=truth[key]
        q=a["result"]
        require(a["stamp"]==r["stamp"] and a["stamp"]["input"]==validation["input"] and
                a["stamp"]["model"]==model.fingerprint and a["stamp"]["code"]==sha("paired/trial.py")
                and set(a["models"])==candidate,"trial binding")
        require(again["retention"]==digest(r) and again["stamp"]==dict(code=sha(replay.__file__),
                model=model.fingerprint,reference=sha("experiments/duality.cpp")) and
                set(again["methods"])==set(r.get("methods",{})),"replay binding")
        require(q["proof"]["model"]==model.fingerprint and q["proof"]["diagnosis"]==q["label"] and
                q["proof"]["scores"]==q["scores"] and q["proof"]["budget"]==2 and
                q["proof"]["status"]==("unresolved" if q["label"] is None else "stable" if q["stable"] else "flip"),
                "deletion proof")
        require(q["gate"]==decisions(model,gate,q["features"]) and q["visits"]==48*1177,"coverage")
        require(a["models"][chosen]["scores"]==q["scores"] and a["models"][chosen]["depth"]==q["depth"],"deployment")
        hist=q["counts"]
        require(len(hist)==7 and all(len(t)==49 for t in hist) and
                all(sum(t)==comb(48,k) for k,t in enumerate(zip(*hist))),"coefficients")
        distances=[next((j for j,v in enumerate(t) if v),None) for t in hist]
        require(q["distances"]==distances and q["depth"]==min((d for d in distances if d),default=None),"minimum")
        w=names.index(q["label"]) if q["label"] is not None else -1
        require(hist[w][0]==1 and len(q["singles"])==48-hist[w][1] and
                len(q["pairs"])==1128-hist[w][2],"reversals")
        require(all(g["stamp"][k]==v for k,v in dict(model=model.fingerprint,code=sha("paired/outages.py"),
                reference=sha("experiments/groupcheck.cpp")).items()),"group binding")
        for field,n in (("counts",18),("route",6),("batch",12)):
            require(len(g[field])==7 and all(len(v)==n+1 for v in g[field]) and
                    all(sum(col)==comb(n,j) for j,col in enumerate(zip(*g[field]))),"group counts")
        require(fast["counts"]==digest(hist) and fast["binding"]["model"]==model.fingerprint and
                fast["binding"]["reverse"]==sha("manyworlds/v3/reverse.py") and
                fast["binding"]["implementation"]==sha("experiments/census.cpp"),"acceleration check")
        acc.append(fast)
        required=[]
        for d in distances:
            required+=["unsat"] if d is None else ["unsat","sat"]
        require(z["answers"]==required,"SMT receipt")
        solver.update(required)
        versions.add(z["version"])
        totals.update(visits=q["visits"],raw=q["input_bytes"],index=q["index_bytes"],
                      comparisons=1177*12,states=1177*2)
        if y["service"] is None:
            require(r["control"] and y["stratum"]=="control","invalid control")
            controls.append((a,y))
            continue
        require(not r["control"] and len(r["methods"])==17 and sorted(r["sage"]["order"])==list(range(48)),"sampler")
        selected[key]=r["methods"]["collector"]["keep"]
        extra[key]=again["methods"]
        for method,rec in r["methods"].items():
            rr=extra[key][method]
            require(rr["masks"]==1+len(rec["keep"])+comb(len(rec["keep"]),2),"raw masks")
            if not rec["index"]:
                require(rr["raw_label"]==rec["label"] and rr["raw_scores"]==rec["scores"] and
                        rr["raw_stable"]==rec["stable"] and rec["changes"]==rec["raw_changes"],"raw replay")
            require((rec["cap"] is None or rec["bytes"]<=rec["cap"]) and rec["raw_bytes"]<=rec["bytes"]
                    and rec["injected_kept"]==len(set(rec["keep"]).intersection(y["injected_indices"]))
                    and rec["stable"]==bool(rec["depth"] and rec["depth"]>2),"cap or status")
            if rec["index"] or method=="full":
                require(rec["label"]==q["label"] and rec["depth"]==q["depth"] and rec["scores"]==q["scores"]
                        and not any(rec["changes"]),"lossy archive")
        require(r["methods"]["pivotal_20"]["index"]==fast["archive"] and
                r["methods"]["votes"]["index"]==q["index_hash"] and
                r["methods"]["full"]["bytes"]==q["input_bytes"],"archive cross-check")
        if q["label"]==y["service"] and not q["singles"] and len(q["pairs"])==1:
            unique.append(key)
            if q["proof"]["after"] is None:
                none_pairs.append(key)
        if q["stable"] and q["label"]!=y["service"]:
            failures.append(key)
        data.append((a,y))
        grouped_rows.append((g,a,y))
        sampled.append(r)
    require(len(data)==768 and len(controls)==192 and digest(selected)==fixed["keep_sha256"]
            and fixed["totals"]["mismatches"]==0,"complete cases or Collector")
    outcome=scores(data,chosen)
    result=outcome["models"][chosen]
    require(len(failures)==result["stable_wrong"],"stable error credit")
    outcome.update(strata={k:scores([(a,y) for a,y in data if y["stratum"]==k],chosen) for k in STRATA},
                   gates=gate_report(data,controls),groups=grouped(grouped_rows,names),
                   policies=policy_report(sampled,truth,extra),curve=curve(data,names),
                   depth=Counter(str(a["result"]["depth"]) for a,y in data),
                   unsupported_pairs=none_pairs,unique_pairs=unique,stable_failures=failures,
                   solver=dict(versions=sorted(versions),answers=dict(solver)),
                   count_us=times(a["result"]["count_ns"] for a,y in data),
                   check_us=times(a["result"]["check_ns"] for a,y in data),
                   acceleration={k:times(r[k] for r in acc) for k in ("packed_ns","native_ns","reverse","recompute")},
                   sage_fallback=sum(bool(r["sage"]["detail"]["fallback"]) for r in sampled),
                   totals=dict(totals,windows=len(acc),algebraic=len(acc)*(1<<48),
                               group_assignments=len(acc)*(1<<18),influence_coefficients=len(acc)*48**2,
                               count_coefficients=len(acc)*7*49))
    return outcome


def tables(s):
    out=[]
    for k,r in s["policies"].items():
        columns={f:r[f] for f in ("correct","stable_correct","stable_wrong","new_stable_wrong","unsupported",
                 "bytes","raw_bytes","share","traces","recall","injected_kept","windows_hit","changes","raw_changes",
                 "raw_only_correct","raw_only_stable_wrong","raw_only_unsupported","raw_inferences")}
        out.append(dict(policy=k,**columns,**{m+"_us":v["p50"] for m,v in r["time_us"].items()}))
    return {"policies":out,"curve":s["curve"]}


def run(root,dest):
    dest.mkdir(exist_ok=True,parents=True)
    for group in GROUPS:
        persist(root,dest,group)
    src=root/"collector.json"
    if not (dest/src.name).exists():
        copyfile(src,dest/src.name)
    require(sha(src)==sha(dest/src.name),"changed Collector report")
    result=report(dest)
    write(dest/"summary.json",result)
    for name,rows in tables(result).items():
        with (dest/(name+".csv")).open("w",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print("Full",result["models"][result["selected"]],flush=True)
    print(result["totals"],result["unique_pairs"],result["solver"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=DEST)
    p.add_argument("--run",type=Path,default=RUN)
    a=p.parse_args()
    run(a.run,a.out)
