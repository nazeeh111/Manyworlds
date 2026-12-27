#!/usr/bin/env python3
"""Offline v2 release checks. No compiler, neural runtime or solver required."""
import argparse
import csv
import hashlib
from pathlib import Path

import check_v2
from check_archive import Verifier
from experiments.challenge import digest_scores
from experiments.io import labels, read, sha, stream
from experiments.native import masks
from manyworlds.model import winner, wire_size
from manyworlds.otlp import assemble, requests
from manyworlds.v2.audit import audit, solve
from manyworlds.v2.model import Model
from round2.challenge import DATA, WEIGHTS
from round2.freeze import verify as commitment
from round2.lock_transfer import verify as transfer_commitment
from round2.records import DEST, archived, ensure
from round2.report import aggregate, times


def files():
    paths={}
    for row in (DEST/"SHA256SUMS").read_text().splitlines():
        expected,filename=row.split("  ",1)
        ensure(filename not in paths and filename.startswith(("v2/","round2/","web/","docs/","tests/","experiments/","check","verify_v2"))
               and ".." not in Path(filename).parts and Path(filename).resolve().is_relative_to(Path.cwd())
               and sha(filename)==expected,"checksum drift "+filename)
        paths[filename]=expected
    for group in (Path("v2/results"),Path("v2/data"),Path("v2/weights"),Path("v2/examples")):
        members={str(p) for p in group.rglob("*") if p.is_file() and not p.name.startswith(".") and p.name!="SHA256SUMS" and p.suffix!=".md"}
        ensure(members<=paths.keys(),"missing file digests "+str(group))
    print("Verified",len(paths),"release file digests.",flush=True)


def example(m,model):
    folder=Path("v2/examples")
    incident=read(folder/"incident.json")
    captured=assemble(requests(folder/"otlp/traces.jsonl"),requests(folder/"otlp/logs.jsonl"))
    ensure(captured==incident,"OTLP reassembly")
    p=read(folder/"proof.json")
    ensure(audit(model,incident)==p,"witness changed")
    check_v2.verify(m,incident,p,2)
    receipt=read(folder/"receipt.json")
    Verifier(m,incident,2).verify(receipt,minimum=True)
    ensure([incident[i] for i in receipt["kept"]]==read(folder/"archive.json"),"archive contents")
    summary=read(folder/"case.json")
    ensure(summary["id"]==read(DEST/"challenge.json")["unique_correct_pairs"][0],"example selection")
    values=[]
    changes=[]
    _,ballots=model.encode(incident)
    with (folder/"worlds.csv").open() as f:
        for d,r in zip(masks(len(incident)),csv.DictReader(f),strict=True):
            ensure([str(v+1) for v in d]==[v for v in (r["remove_a"],r["remove_b"]) if v],"mask order")
            z=model.scores([b for i,b in enumerate(ballots) if i not in d])
            ensure(z==tuple(int(r[s]) for s in model.services)
                   and model.services[winner(z)]==r["diagnosis"],"example scores")
            if r["diagnosis"]!=p["diagnosis"]:
                changes.append([v+1 for v in d])
            values.extend(z)
    ensure(digest_scores(values)==summary["full_sha256"] and changes==[[9,25]],"unique pair")
    print("Case 0200 passed. Only traces 9 and 25 together reverse dispatch to stock.",flush=True)


def full(m,model,start,step):
    import round2.smt
    from round2.policies import select
    truth=labels(DATA,"test")
    rule=read("v2/otel/rule.json")
    n=0
    for i,((key,obs),q,t,s,z3) in enumerate(zip(stream(DATA,"test"),archived(DEST,"checks"),
                                     archived(DEST,"trials"),archived(DEST,"sage"),archived(DEST,"smt"),strict=True)):
        if i%step!=start:
            continue
        ensure(key==q["id"] and len(obs)==48,"raw case binding")
        if key=="test-0200":
            ensure(obs==read("v2/examples/incident.json"),"example binding")
        for k,p in [(2,q["proof"]),(4,q["proof4"])]:
            ensure(audit(model,obs,k)==p,"portable proof")
            check_v2.verify(m,obs,p,k)
        engine=Verifier(m,obs,2)
        engine.verify(q["receipt"],minimum=True)
        prices=list(map(wire_size,obs))
        ensure(prices==t["price"],"prices")
        matrix=[]
        flips=[[],[]]
        labels_seen=[]
        for d in masks(48):
            w,values=engine.reference[sum(1<<j for j in d)]
            if d and w!=labels_seen[0]:
                flips[len(d)-1].append(list(d))
            labels_seen.append(w)
            matrix.extend(values)
        ensure(digest_scores(matrix)==q["full_sha256"] and flips==[q["singles"],q["pairs"]],"fresh score digest")
        ensure(hashlib.sha256(bytes(labels_seen)).hexdigest()==t["labels_sha256"],"label digest")
        body,_=round2.smt.encode(m,obs,q)
        ensure(hashlib.sha256(body.encode()).hexdigest()==z3["sha256"],"SMT query drift")
        _,rows=model.encode(obs)
        for name,keep,_,cap,_ in select(model,obs,rule,s):
            result=t["methods"][name]
            ensure(keep==result["keep"] and cap==result["cap"],"selection "+name)
            out=solve(model,[rows[j] for j in keep],2)
            ensure(out["scores"]==result["scores"] and out["certified_through"]==result["depth"]-1 and
                   result["injected_kept"]==len(set(keep).intersection(truth[key]["injected_indices"])),
                   "retained inference "+name)
        n+=1
        if n%32==0:
            print("Replayed",n,"incidents in this shard.",flush=True)
    ensure(n==len(range(start,768,step)),"incomplete raw replay")
    print("Raw inputs, diagnosis and archive proofs, solver inputs, and policy decisions passed.",flush=True)


def policy_summary():
    """Check both per-policy totals and transitions into stable failure."""
    from collections import Counter
    from round2.records import METHODS
    report=read(DEST/"policy-check.json")
    ensure(report["model"]==sha(WEIGHTS) and report["trials"]==sha(DEST/"trials.jsonl.gz")
           and report["score_mismatches"]==0, "policy input binding")
    totals={k:Counter() for k in METHODS}
    for trial in archived(DEST,"trials"):
        base=trial["methods"]["full"]
        for name,r in trial["methods"].items():
            n=len(r["keep"])
            # An observation survives the local masks drawn from the other n−1 positions.
            fail=r["stable_wrong"]
            totals[name].update(cases=1, bytes=r["bytes"], local_masks=1+n*(n+1)//2,
                                fresh_survivors=n*(1+(n-1)*n//2), original_masks=1177, scores=7062,
                                correct=int(r["correct"]), stable_correct=int(r["stable_correct"]),
                                stable_wrong=int(fail), new_stable_wrong=int(fail and not base["stable_wrong"]),
                                correct_to_stable_wrong=int(fail and base["correct"]),
                                stable_wrong_lost=int(base["stable_wrong"] and not fail),
                                changed_labels=sum(r["disagreements"]), unsupported=int(not r["positive"]))
    ensure(report["methods"]=={k:dict(v) for k,v in totals.items()}, "policy outcomes")
    ensure(report["totals"]=={k:sum(t[k] for t in totals.values()) for k in
                             ("local_masks","fresh_survivors","original_masks","scores")}, "policy coverage")
    print("All policy outcomes and transitions into stable failure reconcile.",flush=True)


def supplements():
    """Reconcile the post-trial reports with their own per-incident rows."""
    from round2.records import ids
    from round2.native import MODES
    cpu=read(DEST/"cpu.json")
    raw=cpu["samples_ns"]
    ensure([row["id"] for row in raw]==ids(),"CPU measurement coverage")
    for source in ("full","archive"):
        for mode in MODES:
            ensure(cpu["summary_us"][source][mode]==times(row[source][mode] for row in raw),"kernel CPU times")
    measured=read(DEST/"selection-cpu.json")
    traces=measured["rows"]
    ensure([z["id"] for z in traces]==ids()[16::32],"selection sample")
    for policy,fields in measured["summary_us"].items():
        for cost,expected in fields.items():
            ensure(times(r["measurements_ns"][policy][cost] for r in traces)==expected,"selector CPU times")
    alternate=read(DEST/"obstructions.json")
    verified=[]
    for q,x in zip(archived(DEST,"checks"),alternate["cases"],strict=True):
        ensure(q["id"]==x["id"],"alternate optimizer case order")
        if x["status"]=="verified":
            ensure(x["price"]==q["receipt"]["bytes"],"minimum price disagreement")
            verified.append(x)
        else:
            ensure(x["status"]=="unresolved","invalid optimizer verdict")
    report=alternate["report"]
    ensure(report["verified"]==len(verified) and report["unresolved"]+len(verified)==len(ids())
           and report["source"]==sha("experiments/obstructions.cpp")
           and report["proof_bytes"]==sum(r["receipt_bytes"] for r in verified)
           and report["subset_changes"]==sum(not r["same_subset"] for r in verified),"optimizer summary")
    for key,name in [("cpu","native"),("wrapper","wrapped"),("python","portable"),("check","checker")]:
        ensure(report[name+"_us"]==times(r[key+"_ns"] for r in verified),"optimizer CPU times")
    extra=read(DEST/"controls.json")
    for section,stats in extra["summary"].items():
        cohort=[r for r in extra["episodes"] if section in ("all",r["stratum"])]
        ensure(len(cohort)==stats["n"],"controls coverage")
        for field in ("route","peak","joint"):
            ensure(sum(r[field] for r in cohort)==stats[field],"control total")
        for name in ("counts","channels"):
            for field in ("correct","stable_correct","stable_wrong"):
                ensure(sum(r[name][field] for r in cohort)==stats[name][field],"alarm counter")
    ext=read(DEST/"nezha-check.json")
    later=read(DEST/"nezha-later.json")
    ensure(len(ext["episodes"])==len(later["cases"])==49 and ext["mismatches"]==0,"external coverage")
    for record,case in zip(ext["episodes"],later["cases"],strict=True):
        n=case["traces"]
        ensure(record["id"]==case["id"] and record["singles"]==n and record["pairs"]==n*(n-1)//2
               and record["worlds"]==1+n*(n+1)//2 and record["values"]==record["worlds"]*case["services"]
               and case["models"]["adapted"]["safe"]==(0 if record["one"] else 1 if record["two"] else 2),
               "external deletion check")
    for k in ("worlds","singles","pairs","values"):
        ensure(sum(v[k] for v in ext["episodes"])==ext[k],"external totals")
    print("Independent price, timing, diagnostic control and external reports reconcile.",flush=True)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--full",action="store_true",help="also re-evaluate all raw incidents and proofs")
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    a=ap.parse_args()
    if not 0<=a.start<a.step<=768:
        ap.error("invalid shard")
    commitment()
    transfer_commitment()
    files()
    model=Model.read(WEIGHTS)
    m=read(WEIGHTS)
    example(m,model)
    policy_summary()
    supplements()
    report=aggregate(DEST)
    ensure(report==read(DEST/"summary.json"),"reported numbers differ from the 768 trial records")
    with (DEST/"policies.csv").open() as f:
        table=list(csv.DictReader(f))
    expected_rows={(k,p) for k in ["all",*report["by_stratum"]] for p in report["methods"]}
    ensure({(r["stratum"],r["method"]) for r in table}==expected_rows and len(table)==len(expected_rows),
           "duplicate or missing CSV policy")
    for row in table:
        group=report if row["stratum"]=="all" else report["by_stratum"][row["stratum"]]
        p=group["methods"][row["method"]]
        for k,val in row.items():
            if k in ("stratum","method"):
                continue
            expected=p["us"][k.removesuffix("_median_us")]["p50"] if k.endswith("_median_us") else p[k]
            ensure(str(expected)==val,"incorrect CSV cell")
    print("All 768 recorded outcomes, caps, stable failures and cost summaries reconcile.",flush=True)
    if a.full:
        full(m,model,a.start,a.step)
        if a.start==0:
            from round2.transfer import run
            for split in ("early","later"):
                ensure(run(split)==read(DEST/("nezha-"+split+".json")),"transfer replay "+split)
            print("Both Nezha feature tables replayed.",flush=True)


if __name__=="__main__":
    main()
