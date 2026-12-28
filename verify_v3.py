#!/usr/bin/env python3
"""Offline release checks for both v3 studies. Add --full for fresh raw inference."""
import argparse
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path

import check_v3
import check_counts
import check_dependence
from experiments.challenge import digest_scores
from experiments.io import read,labels,sha,stream
from experiments.native import masks
from manyworlds.model import canonical,digest,require,wire_size
from manyworlds.otlp import assemble,requests
from manyworlds.v3 import Model,audit,spectrum,label,paths
from manyworlds.v3.__main__ import ordered_groups
from manyworlds.v3.archive import Encoder,decode,importance
from manyworlds.v3.collector import screen
from manyworlds.v3.outages import diagram,distribution,group_paths
from manyworlds.v3.reverse import reverse_pivotal
from paired import report as later,risks,wire,caps,sparse
from paired.configure import check_config
from paired.freeze import verify as freeze
from paired.outages import blocks
from paired.trial import FOLDER,WEIGHTS as SECOND
from economy import trial as direct
from economy.freeze import verify as third_lock
from round2.report import times
from round3 import report as earlier
from round3.calibrate import WEIGHTS as FIRST
from round3.capture import stream as triples,ARMS,DATA
from round3.solver import encode

ROOT=Path("v3")
MANIFEST=ROOT/"SHA256SUMS"


def manifest(path):
    seen=set()
    for line in path.read_text().splitlines():
        h,filename=line.split("  ",1)
        p=Path(filename)
        require(not p.is_absolute() and p.resolve().is_relative_to(Path.cwd()) and not p.is_symlink()
                and not any(item.startswith(".env") or item==".." for item in p.parts)
                and filename not in seen and len(h)==64 and sha(p)==h,"file mismatch "+filename)
        seen.add(filename)
    return seen


def verify_csv(path,expected):
    with path.open(newline="") as f:
        records=csv.DictReader(f)
        require(records.fieldnames==list(expected[0]),"CSV columns "+str(path))
        for v,row in zip(records,expected,strict=True):
            require(v=={k:"" if x is None else str(x) for k,x in row.items()},"CSV cell drift "+str(path))


def aggregates():
    a=earlier.report(earlier.DEST)
    require(canonical(a)==canonical(read(earlier.DEST/"summary.json")),"first study totals")
    verify_csv(earlier.DEST/"curve.csv",a["curve"])
    verify_csv(earlier.DEST/"policies.csv",earlier.cells(a))
    timing=[]
    for r,x,t in zip(*(earlier.archived(earlier.DEST,k) for k in ("accelerate","extended","retention")),strict=True):
        require(r["counts"]==digest(x["arms"]["incident"]["counts"]) and
                r["archive"]==t["methods"]["pivotal_20"]["summary_digest"] and
                r["binding"]["runner"]==sha("round3/accelerate.py") and
                r["binding"]["implementation"]==sha("experiments/census.cpp"),"first acceleration")
        timing.append(r)
    cpu={k:times(r[k] for r in timing) for k in ("native_ns","packed_ns","reverse","recompute")}
    print("First study",a["correct"],"correct,",a["stable_wrong"],"stable failures. All-size median",
          cpu["native_ns"]["p50"],"us.",flush=True)
    b=later.report(later.DEST)
    require(canonical(b)==canonical(read(later.DEST/"summary.json")),"replication totals")
    for name,rows in later.tables(b).items():
        verify_csv(later.DEST/(name+".csv"),rows)
    w=wire.summary(later.DEST,later.DEST)
    require(w==read(later.DEST/"wire.json"),"transcoding totals")
    verify_csv(later.DEST/"wire.csv",[dict(policy=k,**v) for k,v in w["policies"].items()])
    require(caps.summary(later.DEST,later.DEST)==read(later.DEST/"compressed.json"),"gzip totals")
    require(sparse.summary(later.DEST,later.DEST)==read(later.DEST/"sparse.json"),"sparse totals")
    risk=risks.summarize(later.DEST)
    require(risk==read(later.DEST/"dependence.json"),"dependence totals")
    m=b["models"][b["selected"]]
    print("Replication",m["correct"],"correct,",m["stable_wrong"],"stable failures.",
          b["totals"]["group_assignments"],"group assignments.",flush=True)
    external=read(earlier.DEST/"external.json")
    cs=external["cases"]
    require(external["source"]==sha("v2/data/nezha-later.json.gz") and external["model"]==Model.read(FIRST).fingerprint
            and len(cs)==external["n"]==49 and sum(z["correct"] for z in cs)==external["correct"]
            and sum(z["stable"] and not z["correct"] for z in cs)==external["stable_wrong"]
            and sum(z["coefficients"] for z in cs)==external["coefficients"]
            and all(len(z["by_deleted"])==z["traces"]+1 and z["by_deleted"][0]==int(z["correct"])
                    and z["worlds"]==1<<z["traces"] and z["correct"]==(z["label"]==z["truth"])
                    for z in cs),"external records")
    require(read("v3/paired/weights/timing-rule.json")==direct.specs()["timing_rule"],"timing rule export")
    c=direct.summary_report(direct.RESULTS)
    require(c==read(direct.RESULTS/"summary.json"),"direct pricing totals")
    print("Training comparison",c["model_windows"],"model-window pairs,",
          c["scores"],"scored entries in the reference.",flush=True)
    return a,b


def example(folder,path,summary,data):
    case=read(folder/"case.json")
    x=read(folder/"incident.json")
    require(case["id"]==summary["unique_pairs"][0] and
            read(folder/"assignment.json")==labels(data,"test")[case["id"]],"example selection")
    require(assemble(requests(folder/"otlp/traces.jsonl"),requests(folder/"otlp/logs.jsonl"))==x,"OTLP roundtrip")
    spec=read(path)
    m=Model.read(path)
    cert=read(folder/"proof.json")
    require(audit(m,x,2)==cert and cert["status"]=="flip" and cert["diagnosis"]==case["truth"],"example proof")
    base=check_counts.verify(spec,x,cert,2)
    enc=Encoder(m,x)
    require(base["counts"]==spectrum(m,enc.rows)["counts"]==read(folder/"counts.json")["counts"],"example counts")
    require(base["distances"]==[v["distance"] for v in case["targets"]],"target distances")
    parts=reverse_pivotal(m,enc.rows)
    enc._values=importance(parts)
    for filename,field in (("index.mw","index"),("retained.mw","archive")):
        frame=(folder/filename).read_bytes()
        limit=case[field]["cap"]
        require(enc.build(limit)==(frame,case[field]),"archive generation")
        receipt=check_v3.verify_archive(spec,x,frame,limit)
        require(receipt["sha256"]==case[field]["digest"],"archive bytes")
    changes=[]
    fresh=[check_v3.cast(spec,o) for o in x]
    with (folder/"scores.csv").open() as f:
        for d,r in zip(masks(len(x)),csv.DictReader(f),strict=True):
            require([str(v+1) for v in d]==[v for v in (r["first"],r["second"]) if v],"example order")
            scores=check_v3.evaluate(spec,[row for j,row in enumerate(fresh) if j not in d])
            service=check_v3.label(scores)
            name=spec["services"][service] if service is not None else "unsupported"
            require(scores==[int(r[s]) for s in spec["services"]] and name==r["diagnosis"],"example score")
            if name!=cert["diagnosis"]:
                changes.append([i+1 for i in d])
    require(changes==[sorted(case["trigger"])] and len(changes[0])==2,"unique pair")
    groups=read(folder/"groups.json")
    g=diagram(m,enc.rows,ordered_groups(groups,digest(x)))
    q=read(folder/"outages.json")
    require(groups==dict(incident=digest(x),groups=blocks(x),order=list(blocks(x))) and
            q["counts"]==distribution(g) and q["paths"]==group_paths(g) and
            q["nodes"]==len(g["nodes"]) and q["work"]==g["work"],"example groups")
    check_dependence.verify(spec,x,read(folder/"dependence.json"),Fraction(19,100))
    print(case["id"],changes[0],cert["diagnosis"],"to",cert["after"],"checked.",flush=True)


def quick():
    names=manifest(MANIFEST)
    for folder in ("v3","manyworlds","paired","round3","lab","formal","economy","paper"):
        for p in Path(folder).rglob("*"):
            if p.is_file() and p!=MANIFEST and not any(t.startswith(".") or t=="__pycache__" for t in p.parts):
                require(str(p) in names,"missing release file "+str(p))
    require({"docs/v3.html","verify_v3.py","check_counts.py","output/pdf/Manyworlds-3.pdf"}<=names,"manifest scope")
    manifest(ROOT/"paired/group-files.sha256")
    third_lock()
    check_config()
    print("Verified three prospective locks and",len(names),"file digests.",flush=True)
    a,b=aggregates()
    example(ROOT/"examples/0469",FIRST,a,DATA)
    example(ROOT/"paired/example",SECOND,b,FOLDER)


def trace_test(spec,m,obs,q,solver,reference,batch):
    n=len(obs)
    require(n==48 and q["input_bytes"]==sum(map(wire_size,obs)),"window size")
    proof=audit(m,obs,2)
    require(proof==q["proof"],"raw proof")
    enc=Encoder(m,obs)
    hist=check_counts.verify(spec,obs,proof,2)["counts"]
    require(hist==q["counts"]==spectrum(m,enc.rows)["counts"],"count disagreement")
    scores,targets=paths(m,enc.rows)
    require(q["targets"]==[targets.get(t) for t in [*range(6),None]] and scores==q["scores"],"target drift")
    frame,info=enc.build()
    check=check_v3.verify_archive(spec,obs,frame,len(frame))
    require(check["sha256"]==q["index_hash"] and len(frame)==q["index_bytes"],"archived model")
    front,back,visits=reference.worlds(spec,obs)
    require(front[:]==batch.worlds(enc.rows) and visits==q["visits"] and q["forward"]==digest_scores(front)
            and q["reverse"]==digest_scores(back),"independent raw replay")
    changes=[[],[]]
    w=label(scores)
    for i,d in enumerate(masks(n)):
        require(m.scores([enc.rows[j] for j in d])==back[6*i:6*i+6],"survivor basis")
        if d and label(front[6*i:6*i+6])!=w:
            changes[len(d)-1].append(list(d))
    require(changes==[q["singles"],q["pairs"]],"mask catalogue")
    body,answers=encode(spec,obs,q)
    require(sha256(body.encode()).hexdigest()==solver["hash"] and answers==solver["answers"],"solver input")
    return enc


def full(study,start,step):
    from round3.native import Batch,Dual
    from paired.outages import Enumerate,analyze
    if study=="economy":
        m=direct.specs()
        models={k:Model.from_dict(x) for k,x in m.items()}
        reference=Dual()
        batch=Batch(models["state"])
        kernel=direct.Census()
        checked=0
        for i,((key,x),rec) in enumerate(zip(stream(direct.HOLDOUT,"test"),direct.archived(direct.RESULTS),strict=True)):
            require(rec["id"]==key,"direct test identity")
            if i%step!=start:
                continue
            for k,model in models.items():
                fresh=direct.measure(m[k],model,x,reference,kernel,batch)
                old=rec["models"][k]
                fresh.pop("duration_ns")
                old.pop("duration_ns")
                require(fresh==old,"direct test decision "+key+" "+k)
                checked+=1
            if (i-start)%(24*step)==0:
                print(study,key,checked,"model executions",flush=True)
        require(checked==4*len(range(start,direct.COUNT,step)),"incomplete comparison")
        print(study,checked,"models and inputs,",checked*1177*12,"service scores verified.",flush=True)
        return
    first=study=="first"
    path=FIRST if first else SECOND
    m=Model.read(path)
    spec=read(path)
    reference=Dual()
    batch=Batch(m)
    groups=Enumerate() if not first else None
    if first:
        cases=zip(triples("test"),*(earlier.archived(earlier.DEST,g) for g in ("extended","z3","accelerate")),strict=True)
    else:
        cases=zip(stream(FOLDER,"test"),*(later.archived(later.DEST,g) for g in
                  ("diagnosis","solver","accelerate","outages","dependence","wire")),strict=True)
    windows=0
    for i,(record,a,z,fast,*more) in enumerate(cases):
        if i%step!=start:
            continue
        key=a["id"]
        if first:
            require(record["id"]==key,"arm identity")
            for arm in ARMS:
                enc=trace_test(spec,m,record["arms"][arm],a["arms"][arm],z["arms"][arm],reference,batch)
                if arm=="incident":
                    primary=enc
            windows+=3
        else:
            require(record[0]==key,"incident identity")
            obs=record[1]
            primary=trace_test(spec,m,obs,a["result"],z,reference,batch)
            grouped,lp,screened=more
            raw=analyze(spec,m,obs,groups)
            require(all(raw[k]==grouped[k] for k in raw if k not in ("compile_ns","enumerate_ns")),"overlap")
            if lp["certificate"]["status"]=="complete":
                require(check_dependence.verify(spec,obs,lp["certificate"],Fraction(19,100))==lp["check"],"risk")
            require(screen(m,obs)[1]["digest"]==screened["hash"],"Collector rule")
            windows+=1
        impacts=reverse_pivotal(m,primary.rows)
        primary._values=importance(impacts)
        rebuilt=primary.build(sum(len(o)-9 for o in primary.raw)//5)
        require(digest(impacts)==fast["pivotal"] and rebuilt[1]["digest"]==fast["archive"],"ranking")
        if (i-start)%(24*step)==0:
            print(study,key,windows,"executions checked",flush=True)
    expected=len(range(start,768 if first else 960,step))*(3 if first else 1)
    require(windows==expected,"partial scan")
    print(study,windows,"windows,",windows*1177*12,"service scores match fresh inference",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--full",action="store_true",help="recompute from raw OTLP with an independent C++17 reference")
    p.add_argument("--study",choices=("first","paired","economy","all"),default="all")
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    a=p.parse_args()
    require(0<=a.start<a.step,"invalid shard")
    quick()
    if a.full:
        for name in ("first","paired","economy"):
            if a.study in ("all",name):
                full(name,a.start,a.step)
    print("Manyworlds v3 verification passed.")
