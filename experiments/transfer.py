"""Exploratory, metrics-only transfer. See docs/transfer-plan.md for the protocol."""
import argparse
from collections import defaultdict
import csv
import gzip
import json
import math
from pathlib import Path
import subprocess
import urllib.request
import zipfile

from manyworlds.model import canonical,Model,index
from manyworlds.audit import solve
from .native import masks
from .io import read,write,sha

MIRROR="ab921d3132872c4aa6f2c371c4b3575f3e9e9603"
URL="https://codeload.github.com/roshaaann30/root-cause-platform/zip/"+MIRROR
CANDIDATES=("checkoutservice","currencyservice","emailservice","productcatalogservice","recommendationservice")


def extract(root,duckdb):
    """Acquire only named files and verify their content against the pinned hashes."""
    archive=root/"sources/mirror.zip"
    directory=root/"rcaeval"
    manifest=read("experiments/rcaeval.lock.json")
    if not archive.exists():
        archive.parent.mkdir(exist_ok=True,parents=True)
        archive.write_bytes(urllib.request.urlopen(URL,timeout=180).read())
    with zipfile.ZipFile(archive) as z:
        for rel,digest in manifest.items():
            file=directory/rel
            if not file.resolve().is_relative_to(directory.resolve()):
                raise ValueError("invalid path")
            if not file.exists():
                file.parent.mkdir(exist_ok=True,parents=True)
                file.write_bytes(z.read("root-cause-platform-"+MIRROR+"/data/rcaeval/"+rel))
            if sha(file)!=digest:
                raise ValueError("invalid mirror file "+rel)
    sql=Path("experiments/transfer.sql").read_text()
    subprocess.run([str(duckdb.resolve()),"-init","/dev/null","-batch","-c",sql],
                   cwd=directory,check=True)
    cases=defaultdict(lambda:defaultdict(dict))
    with (directory/"zscores.csv").open() as f:
        for row in csv.DictReader(f):
            cases[row["incident"]][row["service"]][int(row["bucket"])]=float(row["z"])
    inputs=[]
    with (directory/"labels.csv").open() as f:
        for row in csv.DictReader(f):
            case=cases[row["incident"]]
            if not all(s in case for s in CANDIDATES) or not all(len(values)==12 for values in case.values()):
                raise ValueError("missing observation "+row["incident"])
            signals={s:[round(v[t],8) for t in range(12)] for s,v in case.items()}
            inputs.append(dict(**row,signals=signals))
    if not len(inputs)==len(cases)==90:
        raise ValueError("expected the full subset")
    return inputs


def evaluate(model,names,signals):
    bins=[[min(23,math.floor(4+3*math.log2(1+signals[s][t]))) for s in names] for t in range(12)]
    rows=[]
    for b in bins:
        votes=[]
        for c,level in enumerate(b):
            q=max(b[:c]+b[c+1:])//3
            votes.append(model.votes[index(level,q,0,0,0,0)])
        rows.append(votes)
    k=len(names)
    answer=solve(rows,model.rank,k,2)
    if answer["status"]=="unresolved":
        raise ValueError("unexpected resource exhaustion")
    # Separate fresh calculation from window magnitudes. No vote array reused.
    minimum=None
    for mask in masks(12):
        by_service=[[] for _ in names]
        for t in range(12):
            if t in mask:
                continue
            sev={s:min(23,int(4+math.log2(1+signals[s][t])*3)) for s in names}
            for c,s in enumerate(names):
                peer=max(v for peer,v in sev.items() if peer!=s)//3
                by_service[c].append(model.votes[1+192*sev[s]+24*peer])
        scores=[sum(sorted(col,reverse=True)[:model.rank]) for col in by_service]
        prediction=scores.index(max(scores))
        if not mask and scores!=answer["scores"]:
            raise AssertionError("base scores differ")
        if prediction!=answer["winner"] and minimum is None:
            minimum=len(mask)
        if list(mask)==answer["removed"] and mask and scores!=answer["after"]:
            raise AssertionError("incorrect witness")
    if (minimum or 0)!=len(answer["removed"]):
        raise AssertionError("incorrect radius")
    peak=max(names,key=lambda s:max(signals[s]))
    total=max(names,key=lambda s:sum(min(20.0,x) for x in signals[s]))
    return {"candidates":k,"diagnosis":names[answer["winner"]],"minimum":minimum,
            "stable":answer["status"]=="stable","peak":peak,"clipped":total}


def run(records,out):
    model=Model.read("weights/joint.json")
    scores=[]
    for row in sorted(records,key=lambda r:int(r["inject_time"])):
        signals=row["signals"]
        results={scope:evaluate(model,names,signals) for scope,names in
                 [("five",CANDIDATES),("all",tuple(sorted(signals)))]}
        scores.append(dict(id=row["incident"],fault=row["fault"],target=row["root_cause_service"],**results))
    if len(scores)!=90 or len({r["id"] for r in scores})!=90:
        raise AssertionError("incomplete evaluation")
    summary={}
    for scope in ["five","all"]:
        counts={key:sum(x[scope][key]==x["target"] for x in scores) for key in ("diagnosis","peak","clipped")}
        counts["stable_correct"]=sum(x[scope]["stable"] and x[scope]["diagnosis"]==x["target"] for x in scores)
        counts["stable_wrong"]=sum(x[scope]["stable"] and x[scope]["diagnosis"]!=x["target"] for x in scores)
        counts["candidate_counts"]=sorted({r[scope]["candidates"] for r in scores})
        counts["by_fault"]={fault:sum(r[scope]["diagnosis"]==r["target"] and r["fault"]==fault for r in scores)
                            for fault in sorted({r["fault"] for r in scores})}
        summary[scope]=counts
    print(summary,flush=True)
    write(out,dict(summary=summary,windows=12,model=model.fingerprint,cases=scores))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--duckdb",type=Path,help="rebuild window features from the upstream parquet mirror")
    ap.add_argument("--scratch",type=Path,default=Path(".work"))
    ap.add_argument("--features",type=Path,default=Path("data/rcaeval-windows.jsonl.gz"))
    ap.add_argument("--out",type=Path,default=Path("results/transfer.json"))
    ns=ap.parse_args()
    if ns.duckdb:
        data=extract(ns.scratch,ns.duckdb)
        blob=b"".join(canonical(x)+b"\n" for x in data)
        if ns.features.exists() and gzip.decompress(ns.features.read_bytes())!=blob:
            raise ValueError("recomputed features differ. Supply a new --features path")
        if not ns.features.exists():
            ns.features.write_bytes(gzip.compress(blob,mtime=0))
    with gzip.open(ns.features,"rb") as f:
        run(list(map(json.loads,f)),ns.out)
