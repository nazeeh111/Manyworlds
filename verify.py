#!/usr/bin/env python3
"""Offline checks for the v1 release. Run in the repository root, Python 3.12."""
import argparse
from collections import Counter
import csv
import hashlib
import itertools
import json
from pathlib import Path

import checker
from experiments.freeze import verify as check_freeze
from experiments.io import read,sha,stream,labels
from experiments.receipts import archived
from manyworlds.audit import audit,solve
from manyworlds.model import Model,wire_size
from manyworlds.retention import retain,static_keep


def expect(test,message):
    if not test:
        raise ValueError(message)


def matrix(scores):
    return hashlib.sha256(b"".join(value.to_bytes(4,"little",signed=True) for row in scores for value in row)).hexdigest()


def example(weights,model):
    x=read("examples/incident.json")
    rows=list(csv.DictReader(Path("examples/worlds.csv").read_text().splitlines()))
    expected=read("examples/example.json")
    expect(expected["incident"]=="test-0017","example")
    pairs=[]
    for k,name in [(1,"stable"),(2,"flip")]:
        p=read("examples/"+name+".json")
        checker.verify(weights,x,p,k)
        expect(p==audit(model,x,k),"example proof drift")
    archive,info=retain(model,x)
    expect(archive==read("examples/retained.json") and info==expected["retention"],"example selection")
    mask_list=list(itertools.chain.from_iterable(itertools.combinations(range(1,49),k) for k in range(3)))
    expect(len(rows)==len(mask_list),"example coverage")
    for d,item in zip(mask_list,rows,strict=True):
        expect([int(s) for s in [item["trace_a"],item["trace_b"]] if s]==list(d),"example mask order")
        v=[int(item[s]) for s in weights["services"]]
        expect(weights["services"][v.index(max(v))]==item["diagnosis"],"example prediction")
        if item["diagnosis"]!="charge":
            pairs.append(d)
    expect(pairs==[(9,10)],"unique reversal")
    expect(matrix([[int(r[s]) for s in weights["services"]] for r in rows])==expected["fresh_matrix_sha256"],"matrix binding")
    print("Example passed. Exactly one reversal, traces 9 and 10.",flush=True)


def main(full):
    freeze=check_freeze()
    print("Freeze, capture digests and collection order passed.",flush=True)
    weights=read("weights/joint.json")
    model=Model.read("weights/joint.json")
    example(weights,model)
    report=read("results/summary.json")
    comparisons=report["policies"]
    check=read("results/challenge.json")
    results=read("results/smt.json")
    external=read("results/transfer.json")
    truth=labels("data","test")
    collector=read("results/collector.json")
    rule=read("otel/rule.json")
    count=Counter()
    totals={key:Counter() for key in comparisons}
    raw=stream("data","test") if full else itertools.repeat(None,384)
    selected=[]
    proofs=list(archived("results","checks"))
    cases=list(archived("results","cases"))
    orders=list(archived("results","unisage"))
    expect(len(proofs)==len(cases)==len(orders)==384,"missing receipts")
    seen=set()
    for i,(cert,case,order,record) in enumerate(zip(proofs,cases,orders,raw,strict=True)):
        key=f"test-{i:04d}"
        expect(cert["id"]==case["id"]==order["id"]==key,"misaligned receipt")
        p=cert["proof"]
        expect(p["model"]==model.fingerprint==case["model"],"model binding")
        expect(cert["freeze"]==sha("data/freeze.json"),"freeze binding")
        expect(cert["worlds"]==1177 and cert["reencoded"]==54192,"fresh replay count")
        expect(len(cert["fresh_matrix_sha256"])==64,"missing digest")
        status=p["status"]
        expected=1 if cert["single_flips"] else 2 if cert["pair_flips"] else 0
        expect(len(p["delete"])==expected and status==("flip" if expected else "stable"),"minimum")
        count[str(expected) if expected else "stable"]+=1
        expect(sorted(order["order"])==list(range(48)),"broken UniSage rank")
        expect(results["queries"][key]["results"]==(["sat","unsat"]+["sat"]*bool(expected)+["unsat"]*(i==17)),"SMT result")
        expect(case["truth"]==truth[key]["service"],"label alignment")
        expect(set(case["methods"])==set(totals),"incomplete policy coverage")
        if full:
            name,x=record
            expect(name==key and len(x)==48,"raw window")
            ids=checker.validate_observations(x)
            expect(not seen.intersection(ids),"reused trace ID")
            seen.update(ids)
            checker.verify(weights,x,p,2)
            expect(audit(model,x,2)==p,"auditor and receipt differ")
            if i==17:
                expect(x==read("examples/incident.json"),"example binding")
            votes=model.encode(x)[1]
            sizes=[wire_size(o) for o in x]
            static=[j for j,o in enumerate(x) if static_keep(o,rule)]
            selected.extend(ids[j] for j in static)
            expect(case["methods"]["collector"]["kept"]==static,"Collector rule")
            if i%48==0:
                print("Raw replay",key,flush=True)
        for policy,info in case["methods"].items():
            t=totals[policy]
            ok=not info["empty"] and weights["services"][info["winner"]]==truth[key]["service"]
            expect(ok==info["correct"],"incorrect answer credited")
            stable=info["status"]=="stable"
            expect(info["stable_wrong"]==bool(stable and not ok),"stable error missed")
            expect(info["stable_correct"]==bool(stable and ok),"stable success missed")
            if policy in ("all_scores","projection"):
                expect(not info["changed_worlds"] and info["winner"]==case["methods"]["full"]["winner"],"lost label")
            t["correct"]+=ok
            t["stable_correct"]+=stable and ok
            t["stable_wrong"]+=stable and not ok
            t["bytes"]+=info["bytes"]
            t["traces"]+=len(info["kept"])
            t["changed_worlds"]+=info["changed_worlds"]
            t["captured"]+=len(set(truth[key]["injected_indices"])&set(info["kept"]))
            if info["cap"] is not None:
                expect(info["bytes"]<=info["cap"],"overspent")
            if full:
                keep=info["kept"]
                expect(sorted(set(keep))==keep and set(keep)<=set(range(48)),"illegal retained set")
                expect(sum(sizes[j] for j in keep)==info["bytes"],"wire sizes")
                result=solve([votes[j] for j in keep],model.rank,len(model.services),2)
                expect(result["winner"]==info["winner"] and result["status"]==info["status"] and
                       len(result["removed"])==(info["depth"] or 0),"retained decision")
    for policy,t in totals.items():
        for metric,value in t.items():
            expect(value==comparisons[policy][metric],policy+" "+metric)
    if full:
        expect(sorted(selected)==collector["selected_ids"],"Collector trace set")
    expect(count==check["minimum"],"challenge totals")
    expect(check["pairs"]+check["singles"]+384==check["worlds"]==451968,"world coverage")
    expect(external["model"]==model.fingerprint and len(external["cases"])==90,"transfer record")
    print("Verified 384 incidents, 21 retention variants, stable-error accounting and the receipt totals.")
    print("Run the native challenge to recreate the fresh score matrices and Z3 to repeat solver queries.")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--full",action="store_true",help="also check all raw proofs, retained decisions, charges and Collector IDs")
    main(ap.parse_args().full)
