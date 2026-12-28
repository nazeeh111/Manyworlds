"""Held-out verifier-cost intervention. No tuning and no training on this deck."""
import argparse
from collections import Counter
import csv
import gzip
import json
from math import comb
from pathlib import Path
import statistics
from time import thread_time_ns as cpu

import check_counts
from experiments.challenge import digest_scores
from experiments.io import read,write,stream,labels,sha
from experiments.native import masks
from manyworlds.model import require,canonical,digest
from manyworlds.v3 import Model,audit,spectrum,label
from paired.trial import configurations,BANK
from round2.report import times,paired,intervals
from round3.accelerate import Census
from round3.native import Batch,Dual
from round3.trial import summary
from .capture import COUNT,GROUPS
from .inputs import WEIGHTS,PRIOR,ROOT,HOLDOUT
from .freeze import verify
from .learn import validate as cost_check

RUN=Path(".work/economy/trial")
RESULTS=ROOT/"results"
KEYS=("state","accuracy","timing_rule","paired")
SIZES=(1,2,3)


def specs():
    with gzip.open(BANK,"rt") as f:
        rule=json.load(f)["clock-rule"]["spec"]
    return dict(state=read(WEIGHTS/"state.json"),accuracy=read(WEIGHTS/"accuracy.json"),
                timing_rule=rule,paired=read(PRIOR))


def measure(spec,model,obs,ref,kernel,batch):
    rows=model.encode(obs)[1]
    result=spectrum(model,rows)
    counts=result["counts"]
    features=summary(model,rows,counts)
    proof=audit(model,obs,2)
    require(proof["scores"]==features["scores"] and proof["diagnosis"]==features["label"],"prediction")
    try:
        independently=check_counts.verify(spec,obs,proof,2,1<<24)
        require(counts==independently["counts"],"independent histogram")
        checked="verified"
    except ValueError as err:
        if str(err)!="unresolved: prefix enumeration limit":
            raise
        checked="unresolved"
    args=kernel.prepare(rows)
    require(kernel.call(args)==counts,"native count")
    measured=[]
    for i in range(3):
        t=cpu()
        current=kernel.call(args,32)
        measured.append((cpu()-t)/32)
        require(current==counts,"measurement result")
    timing=statistics.median(measured)
    a,b,visits=ref.worlds(spec,obs)
    require(a[:]==batch.worlds(rows) and visits==1177*48,"forward replay")
    changes=[[],[]]
    for j,mask in enumerate(masks(48)):
        require(b[j*6:j*6+6]==model.scores([rows[i] for i in mask]),"two-survivor reference")
        if mask and label(a[j*6:j*6+6])!=label(features["scores"]):
            changes[len(mask)-1].append(list(mask))
    owner=label(features["scores"])
    w=owner if owner is not None else -1
    require([len(v) for v in changes]==[comb(48,d)-counts[w][d] for d in (1,2)],"reversals")
    return dict(features,proof=proof,counts=digest(counts),work=result["work"],duration_ns=timing,
                independent=checked,forward=digest_scores(a),reverse=digest_scores(b),visits=visits,
                singles=changes[0],pairs=changes[1])


def run(folder,root,start,step,pilot):
    require(0<=start<step,"shard")
    if not pilot:
        verify()
    else:
        require(folder.resolve()!=HOLDOUT.resolve() and root.resolve()!=RUN.resolve() and
                read(folder/"test.capture.json")["smoke"],"test isolation")
    s=specs()
    models={k:Model.from_dict(v) for k,v in s.items()}
    batch=Batch(models["state"])
    ref=Dual()
    kernel=Census()
    stamp=dict(code=sha(__file__),input=sha(folder/"test.jsonl.gz"),weights=digest(s))
    root.mkdir(parents=True,exist_ok=True)
    for i,(key,obs) in enumerate(stream(folder,"test")):
        if i%step!=start:
            continue
        path=root/(key+".json")
        if path.exists():
            existing=read(path)
            require(existing["id"]==key and existing["stamp"]==stamp,"stale run")
            continue
        shift=i%4
        order=KEYS[shift:]+KEYS[:shift]
        q={k:measure(s[k],models[k],obs,ref,kernel,batch) for k in order}
        part=path.with_suffix(".partial")
        write(part,dict(id=key,models=q,stamp=stamp))
        part.replace(path)
        if (i-start)%(12*step)==0:
            print(key,flush=True)


def metrics(rows):
    stats={}
    main=[x["models"]["state"]["label"]==y["service"] for x,y in rows]
    for k in KEYS:
        r=[a["models"][k] for a,y in rows]
        ok=[v["label"]==y["service"] for v,(x,y) in zip(r,rows,strict=True)]
        correct=sum(ok)
        states=sum(v["work"]["pool_states"] for v in r)
        scores=sum(v["work"]["service_scores"] for v in r)
        stats[k]=dict(n=len(rows),correct=correct,interval=intervals(ok),
                      stable_correct=sum(q["stable"] and o for q,o in zip(r,ok)),
                      stable_wrong=sum(q["stable"] and not o for q,o in zip(r,ok)),
                      unsupported=sum(q["label"] is None for q in r),active=sum(q["active"] for q in r),
                      pool=states,scores=scores,work=states+scores,count_us=times(q["duration_ns"] for q in r),
                      state_minus_this=paired(main,ok),incomplete=sum(q["independent"]!="verified" for q in r))
    return stats


def archived(dest):
    with gzip.open(dest/"checks.jsonl.gz","rt") as f:
        for i,line in zip(range(COUNT),f,strict=True):
            r=json.loads(line)
            require(r["id"]==f"test-{i:04d}","capture order")
            yield r


def summary_report(dest):
    y=labels(HOLDOUT,"test")
    s=specs()
    stamp=dict(code=sha(__file__),input=sha(HOLDOUT/"test.jsonl.gz"),weights=digest(s))
    records=[]
    fingerprints={k:digest(v) for k,v in s.items()}
    for row in archived(dest):
        require(row["stamp"]==stamp and set(row["models"])==set(s),"record stamp")
        require(len({q["proof"]["incident"] for q in row["models"].values()})==1,"raw identity")
        for k,x in row["models"].items():
            require(x["proof"]["model"]==fingerprints[k] and x["proof"]["budget"]==2 and
                    x["proof"]["scores"]==x["scores"] and x["proof"]["diagnosis"]==x["label"] and
                    x["visits"]==48*1177 and x["stable"]==(x["proof"]["status"]=="stable") and
                    (x["label"] is None or x["stable"]==(not x["singles"] and not x["pairs"])),"coverage")
        records.append((row,y[row["id"]]))
    return dict(all=metrics(records),strata={g:metrics([(x,y) for x,y in records if y["stratum"]==g]) for g in GROUPS},
                model_windows=COUNT*4,visits=COUNT*4*48*1177,scores=COUNT*4*1177*12)


def report(root,dest):
    verify()
    dest.mkdir(exist_ok=True,parents=True)
    files=sorted(root.glob("test-*.json"))
    require([f.stem for f in files]==[f"test-{j:04d}" for j in range(COUNT)],"missing trial records")
    path=dest/"checks.jsonl.gz"
    if not path.exists():
        temp=path.with_suffix(".partial")
        with temp.open("xb") as f,gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0) as gz:
            for file in files:
                gz.write(canonical(read(file))+b"\n")
        temp.rename(path)
    for row,file in zip(archived(dest),files,strict=True):
        require(row==read(file),"archive differs")
    x=summary_report(dest)
    write(dest/"summary.json",x)
    print(x["all"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("run","report"))
    p.add_argument("--root",type=Path,default=RUN)
    p.add_argument("--dest",type=Path,default=RESULTS)
    p.add_argument("--smoke",type=Path)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    a=p.parse_args()
    if a.mode=="report":
        report(a.root,a.dest)
    else:
        run(a.smoke or HOLDOUT,a.root,a.start,a.step,bool(a.smoke))
