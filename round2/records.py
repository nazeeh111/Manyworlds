"""Content-addressed, deterministic result logs and cross-run checks."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from experiments.io import labels, read, sha, write
from manyworlds.model import canonical
from manyworlds.v2.model import Model
from .challenge import DATA, RUN, WEIGHTS, metadata
from .native import MODES
from .policies import LIMITS
from .unisage import identity, validate

EXPECTED=768
DEST=Path("v2/results")
GROUPS=("checks","smt","sage","trials")
METHODS=("full","all_scores","archive","head20","collector",
         *[f"{method}_{cap}" for cap in LIMITS for method in ("mw","uniform","tail","unisage")],
         "uniform_equal","tail_equal","unisage_equal")


def ensure(ok,reason):
    if not ok:
        raise ValueError(reason)


def ids():
    return [f"test-{i:04d}" for i in range(EXPECTED)]


def loose(folder,group):
    files=sorted((folder/group).glob("test-*.json"))
    ensure([p.stem for p in files]==ids(),"incomplete logs for "+group)
    for p in files:
        q=read(p)
        ensure(q["id"]==p.stem,"wrong key in "+group)
        yield q


def file_path(dest,group):
    return dest/(group+".jsonl.gz")


def archived(dest,group):
    with gzip.open(file_path(dest,group),"rt") as f:
        for key,line in zip(ids(),f,strict=True):
            q=json.loads(line)
            ensure(q["id"]==key,"archive gap: "+group)
            yield q


def pack(folder,dest,group):
    path=file_path(dest,group)
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        part=path.with_suffix(".partial")
        with part.open("wb") as f,gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0,compresslevel=6) as stream:
            for item in loose(folder,group):
                stream.write(canonical(item)+b"\n")
        part.rename(path)
    for a,b in zip(loose(folder,group),archived(dest,group),strict=True):
        ensure(a==b,"archive mismatch, use a new destination")
    print(group,sha(path),path.stat().st_size,flush=True)


def validate_check(q,stamp):
    ensure(all(q[k]==v for k,v in stamp.items()),"incompatible proof")
    p=q["proof"]
    r=q["receipt"]
    ensure(p["incident"]==r["incident"] and p["model"]==r["model"]==stamp["model"] and
           p["budget"]==r["budget"]==2 and q["worlds"]==1177 and q["fresh_survivors"]==54192,
           "trial binding")
    for size,masks in enumerate((q["singles"],q["pairs"]),1):
        ensure(masks==sorted(masks) and len(set(map(tuple,masks)))==len(masks)
               and all(m==sorted(set(m)) and len(m)==size and 0<=m[0]<=m[-1]<48 for m in masks),
               "invalid reversal list")
    d=1 if q["singles"] else 2 if q["pairs"] else 3
    ensure(p["status"]==("stable" if d==3 else "flip") and p["certified_through"]==d-1
           and len(p["deleted"])==(d if d<3 else 0),"incorrect proof status")
    ensure(r["minimum_bytes"]==q["optimization"]["optimal"] and
           len(r["kept"])==len(set(r["kept"])) and all(0<=i<48 for i in r["kept"]),
           "invalid receipt")
    n=len(r["kept"])
    ensure(q["retained_worlds"]==1+n*(n+1)//2 and
           q["retained_survivors"]==n+n*(n-1)+n*(n-1)*(n-2)//2,"archive coverage")
    deep=q["proof4"]
    ensure(deep["incident"]==p["incident"] and deep["model"]==p["model"]
           and deep["budget"]==4 and deep["scores"]==p["scores"] and deep["diagnosis"]==p["diagnosis"]
           and min(deep["certified_through"],2)==p["certified_through"],"bad deeper check")


def challenge(checks,truth):
    stamp=metadata("test",Model.read(WEIGHTS))
    counts=Counter()
    methods=Counter()
    unique=[]
    failed=[]
    stable=[]
    depth4=Counter()
    largest=(0,None)
    for key,q in zip(ids(),checks,strict=True):
        ensure(key==q["id"],"case order")
        validate_check(q,stamp)
        p=q["proof"]
        d=p["certified_through"]+1
        ok=p["diagnosis"]==truth[key]["service"] and max(p["scores"])>0
        counts["correct"]+=int(ok)
        counts["stable_correct"]+=int(ok and d==3)
        if not ok and d==3:
            failed.append(key)
        if d==3 and ok:
            stable.append(key)
        if ok and d==2 and len(q["pairs"])==1:
            unique.append(key)
        counts[("one","two","stable")[d-1]]+=1
        for field in ("worlds","fresh_survivors","retained_survivors","retained_worlds"):
            counts[field]+=q[field]
        methods[q["checked_by"]]+=1
        deep=q["proof4"]
        depth4[str(len(deep["deleted"])) if deep["status"]=="flip" else deep["status"]]+=1
        counts["optimal"]+=q["receipt"]["minimum_bytes"]
        counts["receipt_bytes"]+=len(canonical(q["receipt"]))
        counts["archive_bytes"]+=q["receipt"]["bytes"]
        counts["obstructions"]+=len(q["receipt"]["obstructions"])
        counts["retained"]+=len(q["receipt"]["kept"])
        counts["pairs_reversed"]+=len(q["pairs"])
        counts["singles_reversed"]+=len(q["singles"])
        counts["bound"]+=p["work"]["path"]=="bound"
        counts["witness"]+=p["work"]["path"]=="witness"
        counts["search"]+=p["work"]["path"]=="search"
        counts["rejoins"]+=p["work"]["rejoins"]
        counts["states"]+=p["work"]["states"]
        nodes=q["optimization"]["work"]["nodes"]
        if nodes>largest[0]:
            largest=nodes,key
    return dict(**counts,windows=EXPECTED,singles=EXPECTED*48,pairs=EXPECTED*1128,depth4=dict(depth4),
                scores_compared=6*counts["worlds"],mismatched_scores=0,archive_label_mismatches=0,
                stable_wrong=len(failed),stable_error_cases=failed,first_stable_correct=stable[0],
                checker=dict(methods),unique_correct_pairs=unique,largest_search_nodes=largest[0],
                largest_search_case=largest[1])


def smt_summary(checks,smt):
    queries=Counter()
    versions=set()
    for c,v in zip(checks,smt,strict=True):
        expected={"base":"sat","safe":"unsat","restoration":"unsat"}
        if c["proof"]["status"]=="flip":
            expected["witness"]="sat"
        if not c["singles"] and len(c["pairs"])==1:
            expected["unique"]="unsat"
        if c["receipt"]["minimum_bytes"]:
            expected["cheaper"]="unsat"
        ensure(v["id"]==c["id"] and v["verdicts"]==expected and len(v["sha256"])==64,
               "solver coverage")
        versions.add(v["solver"])
        queries.update(expected.keys())
    ensure(len(versions)==1,"inconsistent solver versions")
    return {"solver":versions.pop(),"queries":dict(queries),"total":sum(queries.values()),"unknown":0}


def trial_check(trials,checks,sage,truth,collector):
    stamp=identity(DATA,"test")
    raw=read(DATA/"test.capture.json")
    model=Model.read(WEIGHTS)
    seal=sha(DATA/"freeze.json")
    adapter=sha("round2/evaluate.py")
    policy=sha("round2/policies.py")
    rule={}
    fallback=0
    for a,q,s in zip(trials,checks,sage,strict=True):
        key=q["id"]
        y=truth[key]
        ensure(a["id"]==key and a["runner"]==adapter and a["policy"]==policy and
               a["model"]==model.fingerprint and a["telemetry"]==raw["raw_sha256"] and
               a["freeze"]==seal and (a["reps"],a["rounds"])==(32,5),"trial binding "+key)
        validate(s,stamp,key)
        fallback+=s["detail"]["fallback"]
        ensure((a["truth"],a["stratum"],a["kind"],a["injected"])==
               (y["service"],y["stratum"],y["type"],len(y["injected_indices"])),"truth mismatch "+key)
        ensure(set(a["methods"])==set(METHODS) and len(a["price"])==48 and
               a["bytes"]==sum(a["price"]),"selector coverage")
        full=a["methods"]["full"]
        archive=a["methods"]["archive"]
        ensure(full["scores"]==q["proof"]["scores"] and full["depth"]==1+q["proof"]["certified_through"]
               and full["keep"]==list(range(48)) and full["work"]==q["proof"]["work"],"proof vs measurement")
        ensure(archive["keep"]==q["receipt"]["kept"] and archive["bytes"]==q["receipt"]["bytes"] and
               archive["depth"]==full["depth"] and archive["label"]==full["label"] and
               archive["correct"]==full["correct"] and archive["extra"]["optimal"]==q["receipt"]["minimum_bytes"],
               "archive vs certificate")
        for method,r in a["methods"].items():
            chosen=r["keep"]
            ensure(chosen==sorted(set(chosen)) and all(0<=i<48 for i in chosen) and
                   sum(a["price"][i] for i in chosen)==r["bytes"],"telemetry accounting")
            ensure(len(set(chosen).intersection(y["injected_indices"]))==r["injected_kept"],"injection coverage")
            suffix=method.split("_")[-1]
            cap=archive["bytes"] if suffix=="equal" else a["bytes"]*int(suffix)//100 if suffix.isdigit() else None
            ensure(r["cap"]==cap and (cap is None or r["bytes"]<=cap),"packing ceiling")
            ensure(set(r["kernels_ns"])==set(MODES) and all(t>0 for t in r["kernels_ns"].values()),
                   "missing timing")
            scores=r["scores"]
            credited=max(scores)>0 and r["label"]==y["service"]
            ensure(r["label"]==model.services[scores.index(max(scores))] and r["positive"]==(max(scores)>0)
                   and r["correct"]==credited and r["depth"] in (1,2,3)
                   and r["stable_correct"]==(r["depth"]==3 and credited)
                   and r["stable_wrong"]==(r["depth"]==3 and not credited),"credit mismatch")
            if method in ("archive","all_scores","full"):
                ensure(not any(r["disagreements"]),"lost guaranteed label")
            guaranteed=r["extra"].get("certified_through")
            if guaranteed is not None:
                ensure(not any(r["disagreements"][:1+guaranteed]),"false depth claim")
        rule[key]=a["methods"]["collector"]["keep"]
        for name,r in a["models"].items():
            stable=r["status"]=="stable" if name=="v1" else r["depth"]==3
            ensure(not (r["correct"] and r["label"]!=y["service"])
                   and r["stable_wrong"]==(stable and not r["correct"])
                   and r["stable_correct"]==(stable and r["correct"]),"baseline credit")
    ensure(hashlib.sha256(canonical(rule)).hexdigest()==collector["keep_sha256"] and
           collector["config"]==sha("v2/otel/collector.yaml") and collector["windows"]==EXPECTED
           and collector["totals"]["mismatches"]==0,"actual Collector differs")
    return fallback


if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("group",choices=(*GROUPS,"all"))
    ap.add_argument("--run",type=Path,default=RUN)
    ap.add_argument("--out",type=Path,default=DEST)
    args=ap.parse_args()
    for group in GROUPS:
        if args.group in ("all",group):
            pack(args.run,args.out,group)
            if group=="checks":
                report=challenge(archived(args.out,"checks"),labels(DATA,"test"))
                write(args.out/"challenge.json",report)
                print(report)
