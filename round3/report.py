"""Archive source records losslessly, reconcile cross-checks, and produce tables."""
import argparse
from collections import Counter
import csv
import gzip
import json
from math import comb
from pathlib import Path
import statistics
from experiments.io import labels,read,write,sha
from manyworlds.model import canonical,digest,require
from manyworlds.v3.gate import decisions
from manyworlds.v3 import Model
from round2.report import intervals,paired,times
from .capture import ARMS,DATA,STRATA
from .calibrate import WEIGHTS,GATE
from .trial import RUN,DEST,WORLDS,NATIVE
from .supplement import marker
from .timing import METHODS
from .samplers import sage_stamp,check_sage

IDS=[f"test-{i:04d}" for i in range(768)]
GROUPS=("extended","retention","sage","z3","interventions")


def archived(root,group):
    with gzip.open(root/(group+".jsonl.gz"),"rt") as f:
        for key,line in zip(IDS,f,strict=True):
            r=json.loads(line)
            require(r["id"]==key,"record order "+group)
            yield r


def archive(folder,dest,group):
    dest.mkdir(parents=True,exist_ok=True)
    def rows():
        if group=="interventions":
            yield from read(folder/(group+".json"))
        else:
            files=sorted((folder/group).glob("test-*.json"))
            require([p.stem for p in files]==IDS,"incomplete "+group)
            for path in files:
                yield read(path)
    path=dest/(group+".jsonl.gz")
    if not path.exists():
        part=path.with_suffix(".partial")
        with part.open("wb") as f,gzip.GzipFile(filename="",fileobj=f,mtime=0,compresslevel=6,mode="wb") as gz:
            for k,r in zip(IDS,rows(),strict=True):
                require(r["id"]==k,"key mismatch")
                gz.write(canonical(r)+b"\n")
        part.rename(path)
    for a,b in zip(archived(dest,group),rows(),strict=True):
        require(a==b,"archive differs "+group)
    print(group,sha(path),path.stat().st_size,flush=True)


def average(x):
    return round(statistics.mean(x),5)


def rate(x):
    return round(100*statistics.mean(x),4)


def raw_success(a,y):
    return a["label"]==y["service"]


def aggregate(rows):
    n=len(rows)
    main=[x["arms"]["incident"] for x,y,i in rows]
    truth=[y["service"] for x,y,i in rows]
    correct=[m["label"]==t for m,t in zip(main,truth)]
    ok=sum(correct)
    rep=[x["arms"]["repeat"] for x,y,i in rows]
    repair=[x["arms"]["repair"] for x,y,i in rows]
    fixed=[a["label"]!=b["label"] for a,b in zip(main,repair)]
    replay=[a["label"]!=b["label"] for a,b in zip(main,rep)]
    predicted=[i["without_affected"] for x,y,i in rows]
    targeted=[a["label"]!=b for a,b in zip(main,predicted)]
    witness=[]
    for x,y,i in rows:
        a=x["arms"]["incident"]
        if a["proof"]["status"]=="flip":
            witness.append(bool(set(a["proof"]["deleted"])&set(i["affected_ids"])))
    programs={}
    for arm in ARMS:
        o=[(i["outcomes"][arm],i["interventions"]) for x,y,i in rows]
        programs[arm]=dict(calls=sum(v for z,v in o),errors=sum(z["errors"] for z,v in o),
                           **{t+"_per_request_median":round(statistics.median(z[t]/v for z,v in o),2)
                              for t in ("worker_ns","gateway_ns")})
    paired_outcomes={}
    for key in ("worker_ns","gateway_ns","errors"):
        v=[i["outcomes"] for x,y,i in rows]
        k=[i["interventions"] for x,y,i in rows]
        change=[(a["incident"][key]-a["repair"][key])/j for a,j in zip(v,k)]
        drift=[(a["incident"][key]-a["repeat"][key])/j for a,j in zip(v,k)]
        paired_outcomes[key]=dict(incident_minus_repair_median=round(statistics.median(change),2),
                                  incident_minus_repeat_median=round(statistics.median(drift),2))
    inter=dict(repeat_change=sum(replay),repair_change=sum(fixed),affected_deletion_change=sum(targeted),
               label_agreement=sum(q==a["label"] for q,a in zip(predicted,repair)),
               direction_disagreement=sum(a!=b for a,b in zip(targeted,fixed)),paired=paired(fixed,replay),
               repeat_correct=sum(a["label"]==y for a,y in zip(rep,truth)),
               overlap_remaining=sum(y["stratum"]=="overlap" for x,y,i in rows),
               overlap_correct=sum(x["arms"]["repair"]["label"]==y["secondary"]["service"] for x,y,i in rows
                                   if y["stratum"]=="overlap"),
               touches=sum(witness),witnesses=len(witness),programs=programs,differences=paired_outcomes)
    gates={}
    controls=[a for a,(x,y,i) in zip(repair,rows) if y["stratum"]!="overlap"]
    for key in main[0]["gate"]:
        answer=[a["gate"][key] for a in main]
        good=sum(a and b for a,b in zip(answer,correct))
        bad=sum(answer)-good
        gates[key]=dict(accepted=sum(answer),correct=good,wrong=bad,abstained=n-sum(answer),
                        coverage=rate(answer),success=round(100*good/n,4),
                        precision=round(100*good/sum(answer),4) if any(answer) else None,
                        wrong_stable=sum(v["stable"] and not b and a for v,b,a in zip(main,correct,answer)),
                        control_calls=sum(a["gate"][key] for a in controls),controls=len(controls))
    compare={}
    for model in rows[0][0]["models"]:
        items=[x["models"][model] for x,y,i in rows]
        hits=[x["label"]==t for x,t in zip(items,truth)]
        eligible=[x["depth"] is not None for x in items]
        compare[model]=dict(correct=sum(hits),accuracy=rate(hits),active=sum(x["active"] for x in items),
                            stable_correct=sum(bool(x["depth"] and x["depth"]>2 and h) for x,h in zip(items,hits)),
                            stable_wrong=sum(bool(x["depth"] and x["depth"]>2 and not h) for x,h in zip(items,hits)),
                            unsupported=sum(x["label"] is None for x in items),
                            unresolved=sum(x.get("distribution",{}).get("status")=="unresolved" for x in items),
                            count_us=times(x["cpu_ns"] for x in items if x.get("distribution",{}).get("status")!="unresolved"),
                            paired=paired(correct,hits))
    return dict(n=n,correct=ok,accuracy=rate(correct),ci95=intervals(correct),
                stable_correct=sum(a["stable"] and h for a,h in zip(main,correct)),
                stable_wrong=sum(a["stable"] and not h for a,h in zip(main,correct)),
                unsupported=sum(a["label"] is None for a in main),
                active=sum(a["active"] for a in main),one=sum(a["depth"]==1 for a in main),
                two=sum(a["depth"]==2 for a in main),counts_us=times(a["cpu_ns"]["count"] for a in main),
                gates=gates,models=compare,intervention=inter)


def curve(rows):
    result=[]
    for k in range(49):
        total=len(rows)*comb(48,k)
        hit=agree=none=0
        for record,y,_ in rows:
            data=record["arms"]["incident"]
            who=data["label"]
            correct=SERVICES.index(y["service"])
            i=SERVICES.index(who) if who is not None else -1
            hist=data["counts"]
            hit+=hist[correct][k]
            agree+=hist[i][k]
            none+=hist[-1][k]
        result.append(dict(deleted=k,total=total,correct=hit,unchanged=agree,unsupported=none))
    return result


SERVICES=tuple(read(WEIGHTS)["services"])


def policy_stats(rows,base,key):
    selected=[r["methods"][key] for r in rows]
    fields=("correct","stable","bytes","raw_bytes","injected_kept")
    out={k:sum(t[k] for t in selected) for k in fields}
    wrong=[not r["correct"] and r["stable"] for r in selected]
    lost=[r["label"] is None for r in selected]
    methods={mode:times(r["kernels_ns"][mode] for r in selected) for mode in METHODS}
    for f in ("verify","select","decode"):
        methods[f]=times(r[f+"_ns"] for r in selected)
    methods["read"]=times(r["decode_ns"]+r["verify_ns"] for r in selected)
    methods["total"]=times(r["select_ns"]+r["decode_ns"]+r["verify_ns"] for r in selected)
    correct=[r["correct"] for r in selected]
    out.update(n=len(selected),stable_wrong=sum(wrong),stable_correct=out["stable"]-sum(wrong),
               unsupported=sum(lost),accuracy=rate(correct),ci95=intervals(correct),
               changed=sum(sum(r["changes"]) for r in selected),
               changes=[sum(x) for x in zip(*[r["changes"] for r in selected])],
               identical=sum(not any(r["changes"]) for r in selected),
               traces=sum(len(r["keep"]) for r in selected),
               injected_total=sum(r["injected"] for r in rows),
               hit_windows=sum(r["injected_kept"]>0 for r in selected),
               original_bytes=sum(r["bytes"] for r in base),optimal=sum(r["extra"].get("optimal",False) for r in selected),
               full_minus_policy=paired([x["correct"] for x in base],correct),
               new_stable_wrong=sum(a and (v["correct"] or not v["stable"]) for a,v in zip(wrong,base)),
               raw_only_changed=sum(sum(r["raw_changes"]) for r in selected),
               raw_only_correct=sum(r["raw_label"]==y["service"] for r,y in zip(selected,(z["truth"] for z in rows))),
               time_us=methods)
    out["share"]=round(out["bytes"]/out["original_bytes"]*100,5)
    out["recall"]=round(out["injected_kept"]/out["injected_total"]*100,5)
    return out


def report(dest):
    truth=labels(DATA,"test")
    matrix=[]
    retained=[]
    selected={}
    setup=set()
    fallback=0
    frozen=Counter()
    queries=Counter()
    solver_versions=set()
    unique=[]
    unsupported_pairs=[]
    recovered=[]
    errors=[]
    pairs=singles=0
    prefix_jobs=completed_jobs=0
    raw_units=total_bytes=votes_bytes=0
    shared_limit=[]
    triage=read(GATE)
    model=Model.read(WEIGHTS)
    order=sage_stamp("test")
    binding=marker("test")
    clocks={"check":[],"prefix":[],"count":[],"fresh":[]}
    for x,r,s,z,i in zip(*(archived(dest,g) for g in GROUPS),strict=True):
        key=x["id"]
        y=truth[key]
        require(x["stamp"]==binding and set(x["arms"])==set(ARMS),"inputs")
        check_sage(s,order,key)
        require(r["stamp"]["ranking"]==digest(s) and r["stamp"]["model"]==model.fingerprint and
                r["stamp"]["runner"]==sha("round3/retention.py") and r["stamp"]["reps"]==24,"retention stamp")
        setup.add(s["setup_wall_ns"])
        fallback+=int(s["detail"]["fallback"])
        solver_versions.add(z["version"])
        if x["models"]["v2"]["distribution"]["status"]=="unresolved":
            shared_limit.append(key)
        for arm in ARMS:
            q=x["arms"][arm]
            p=q["proof"]
            require(p["model"]==model.fingerprint and p["scores"]==q["scores"] and p["budget"]==2 and
                    p["diagnosis"]==q["label"] and (p["status"]=="stable")==q["stable"],"proof")
            if arm=="incident":
                require(p["incident"]==r["stamp"]["input"],"raw test binding")
            hist=q["counts"]
            require(len(hist)==7 and all(len(col)==49 for col in hist) and
                    all(sum(col)==comb(48,k) for k,col in enumerate(zip(*hist))),"volume")
            dists=[next((j for j,t in enumerate(a) if t),None) for a in hist]
            require(q["distances"]==dists and q["depth"]==min((j for j in dists if j),default=None),"distances")
            w=SERVICES.index(q["label"]) if q["label"] else -1
            require(hist[w][0]==1 and 48-hist[w][1]==len(q["singles"]) and
                    1128-hist[w][2]==len(q["pairs"]) and len({tuple(d) for d in q["pairs"]})==len(q["pairs"]),
                    "reversal counts")
            require(q["gate"]==decisions(model,triage,q["features"]) and q["visits"]==NATIVE*48,"gate or raw visits")
            require((q["frozen_check"]=="unresolved")==(q["local"]>2**21) and q["prefix_check"]=="verified",
                    "checker status")
            if q["frozen_check"]=="unresolved":
                frozen[arm]+=1
            else:
                completed_jobs+=q["local"]
                clocks["check"].append(q["cpu_ns"]["check"])
            clocks["fresh"].append(q["cpu_ns"]["fresh"])
            clocks["count"].append(q["cpu_ns"]["count"])
            clocks["prefix"].append(q["prefix_ns"])
            prefix_jobs+=q["prefixes"]
            raw_units+=q["visits"]
            total_bytes+=q["input_bytes"]
            votes_bytes+=q["index_bytes"]
            expected=[]
            for d in dists:
                expected+=["unsat"] if d is None else ["unsat","sat"]
            require(z["arms"][arm]["answers"]==expected,"solver answers")
            queries.update(expected)
        m=x["arms"]["incident"]
        singles+=len(m["singles"])
        pairs+=len(m["pairs"])
        if raw_success(m,y) and not m["singles"] and len(m["pairs"])==1:
            unique.append(key)
            if m["proof"]["after"] is None:
                unsupported_pairs.append(key)
        if not raw_success(m,y) and m["stable"]:
            errors.append(key)
        gone=set(tuple(d) for d in m["pairs"])
        if any(tuple(sorted([a,j])) not in gone for (a,) in m["singles"] for j in range(48) if j!=a):
            recovered.append(key)
        baseline=r["methods"]["full"]
        require(len(r["methods"])==30 and m["scores"]==baseline["scores"] and m["depth"]==baseline["depth"]
                and m["input_bytes"]==baseline["bytes"] and baseline["raw_bytes"]==baseline["bytes"]
                and m["index_bytes"]==r["methods"]["votes"]["bytes"] and
                m["index_hash"]==r["methods"]["votes"]["summary_digest"],"cross-run checks")
        selected[key]=r["methods"]["collector"]["keep"]
        for key2,a in r["methods"].items():
            require(a["correct"]==(a["label"]==y["service"]) and
                    a["stable"]==bool(a["depth"] and a["depth"]>2) and
                    a["injected_kept"]==len(set(a["keep"])&set(y["injected_indices"])) and
                    (a["cap"] is None or a["bytes"]<=a["cap"]) and a["bytes"]>=a["raw_bytes"],"policy")
            if a["uses_summary"]:
                require(not any(a["changes"]) and a["scores"]==m["scores"] and a["depth"]==m["depth"],
                        "lossy summary")
        require(i["interventions"]==len(y["injected_indices"])==len(i["affected_ids"]),"intervention")
        matrix.append((x,y,i))
        retained.append(dict(r,truth=y))
    collector=read(dest/"collector.json")
    require(collector["keep_sha256"]==digest(selected) and not collector["totals"]["mismatches"] and
            collector["windows"]==len(retained)==768,"Collector binding")
    totals=aggregate(matrix)
    base=[r["methods"]["full"] for r in retained]
    totals.update(policies={k:policy_stats(retained,base,k) for k in retained[0]["methods"]},
                  curve=curve(matrix),stable_failures=errors,unique_pairs=unique,unsupported_pairs=unsupported_pairs,
                  nonmonotone=recovered,shared_limit=shared_limit,
                  sage_fallback=fallback,sage_setup_wall_ns=sorted(setup),single_flips=singles,pair_flips=pairs,
                  strata={g:aggregate([a for a in matrix if a[1]["stratum"]==g]) for g in STRATA},
                  verification=dict(triples=len(retained),executions=3*len(retained),unresolved=dict(frozen),
                    frozen_verified=3*len(retained)-sum(frozen.values()),prefix_verified=3*len(retained),
                    independent_assignments=completed_jobs,prefixes=prefix_jobs,
                    fresh_survivors=raw_units,two_sided_states=2*NATIVE*3*len(retained),scores=12*NATIVE*3*len(retained),
                    algebraic_worlds=3*len(retained)*WORLDS,all_input_bytes=total_bytes,index_bytes=votes_bytes,
                    solver=sorted(solver_versions),queries=dict(queries),cpu_us={k:times(v) for k,v in clocks.items()}))
    require(totals["correct"]==totals["policies"]["full"]["correct"] and
            len(errors)==totals["policies"]["full"]["stable_wrong"],"primary endpoint")
    return totals


def cells(report):
    out=[]
    for name,r in report["policies"].items():
        row={k:r[k] for k in ("bytes","share","raw_bytes","traces","correct","accuracy","stable_correct",
                             "stable_wrong","unsupported","changed","identical","recall","hit_windows",
                             "new_stable_wrong","raw_only_changed","raw_only_correct")}
        out.append(dict(policy=name,**row,**{k+"_us":x["p50"] for k,x in r["time_us"].items()}))
    return out


def run(folder,dest):
    for g in GROUPS:
        archive(folder,dest,g)
    from shutil import copyfile
    require(not (dest/"collector.json").exists() or sha(dest/"collector.json")==sha(folder/"collector.json"),
            "Collector file differs")
    if not (dest/"collector.json").exists():
        copyfile(folder/"collector.json",dest/"collector.json")
    result=report(dest)
    write(dest/"summary.json",result)
    for name,items in [("policies",cells(result)),("curve",result["curve"])]:
        with (dest/(name+".csv")).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=items[0],lineterminator="\n")
            w.writeheader()
            w.writerows(items)
    print(result["verification"],flush=True)
    print("correct",result["correct"],"stable",result["stable_correct"],result["stable_wrong"],
          "unique",result["unique_pairs"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path,default=RUN)
    p.add_argument("--out",type=Path,default=DEST)
    a=p.parse_args()
    run(a.run,a.out)
