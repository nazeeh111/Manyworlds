"""Post hoc test of a weaker ID retention contract at identical hard byte caps."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import thread_time_ns as cpu

import check_sparse
from experiments.io import read,write,stream,sha,labels
from manyworlds.model import digest,require
from manyworlds.v3 import Model
from manyworlds.v3.archive import Encoder
from manyworlds.v3.compressed import unpack
from manyworlds.v3.sparse import build,decode
from round2.report import times
from round3.native import Batch
from round3.retention import predict,matrix,differences
from .report import DEST,archived,persist
from .trial import FOLDER,WEIGHTS,RUN


def run(root,source):
    m=Model.read(WEIGHTS)
    spec=read(WEIGHTS)
    bench=Batch(m)
    folder=root/"sparse"
    folder.mkdir(exist_ok=True,parents=True)
    stamp=dict(inputs=sha(FOLDER/"test.jsonl.gz"),model=sha(WEIGHTS),code=sha(__file__),
               builder=sha("manyworlds/v3/sparse.py"),check=sha("check_sparse.py"))
    for j,((key,obs),a,w,r) in enumerate(zip(stream(FOLDER,"test"),*(archived(source,k)
                    for k in ("diagnosis","wire","retention")),strict=True)):
        require(key==w["id"]==a["id"]==r["id"] and w["incident"]==digest(obs),"source binding")
        path=folder/(key+".json")
        if path.exists():
            prev=read(path)
            require(prev["id"]==key and prev["stamp"]==stamp,"incompatible previous run")
            continue
        result={}
        if not r["control"]:
            t=cpu()
            enc=Encoder(m,obs)
            dt=cpu()-t
            amount=w["methods"]["full"]["gzip"]
            original=matrix(bench,enc.rows)
            for pct in (10,20):
                cap=amount*pct//100
                t=cpu()
                frame,p=build(enc,cap)
                cost=cpu()-t+dt
                result[str(pct)]=p
                if frame is None:
                    continue
                p["select_ns"]=cost
                t=cpu()
                incident,ids,rows,items=decode(m,unpack(frame))
                p["read_ns"]=cpu()-t
                cert=check_sparse.verify(spec,obs,frame,cap)
                require(incident==w["incident"] and rows==enc.rows and
                        all(tid==enc.ids[i] if (rows[i] or i in items) else tid is None for i,tid in enumerate(ids))
                        and items=={i:obs[i] for i in p["kept"]} and
                        cert["stored_sha256"]==p["digest"] and cert["original_ids_known"]==p["original_ids_known"]
                        and cert["retained"]==[i+1 for i in p["kept"]],"archive disagreement")
                z=predict(m,rows)
                require(all(z[k]==a["result"][k] for k in ("label","depth","scores","stable")),"diagnostic drift")
                p.update(z)
                p["changes"]=sum(differences(original,matrix(bench,rows)))
                require(not p["changes"],"changed deletion answer")
        tmp=path.with_suffix(".partial")
        write(tmp,dict(id=key,stamp=stamp,policies=result))
        tmp.replace(path)
        if j%48==0:
            print(key,flush=True)


def summary(dest,source):
    y=labels(FOLDER,"test")
    totals={k:Counter() for k in ("10","20")}
    full=primary=0
    timing={k:[] for k in totals}
    for x,w,a in zip(archived(dest,"sparse"),archived(source,"wire"),archived(source,"diagnosis"),strict=True):
        key=x["id"]
        truth=y[key]
        require(x["stamp"]["code"]==sha(__file__) and x["stamp"]["builder"]==sha("manyworlds/v3/sparse.py")
                and x["stamp"]["check"]==sha("check_sparse.py"),"sparse implementation")
        if truth["service"] is None:
            require(not x["policies"],"controls separate")
            continue
        amount=w["methods"]["full"]["gzip"]
        full+=amount
        primary+=len(truth["injected_indices"])
        for k,total in totals.items():
            z=x["policies"][k]
            require(z["cap"]==amount*int(k)//100,"budget")
            if z["status"]=="unresolved":
                require(z["required"]>z["cap"],"resolution")
                total["unresolved"]+=1
                continue
            correct=z["label"]==truth["service"]
            require(z["status"]=="complete" and z["bytes"]<=z["cap"] and z["changes"]==0
                    and z["scores"]==a["result"]["scores"] and z["stable"]==a["result"]["stable"]
                    and z["label"]==a["result"]["label"] and z["original_ids_known"]+z["original_ids_omitted"]==48,
                    "sparse answer or cap")
            total.update(completed=1,bytes=z["bytes"],traces=len(z["kept"]),ids=z["original_ids_known"],
                         injected=len(set(z["kept"])&set(truth["injected_indices"])),correct=correct,
                         stable_correct=z["stable"] and correct,stable_wrong=z["stable"] and not correct)
            timing[k].append(z)
    result={}
    for k,z in totals.items():
        require(z["completed"]+z["unresolved"]==768,"incomplete run")
        result[k]=dict(z,unresolved=z["unresolved"],recall=round(z["injected"]*100/primary,5),
                       share=round(z["bytes"]*100/full,5) if not z["unresolved"] else None,
                       cpu_us={v:times(row[v] for row in timing[k]) for v in ("select_ns","read_ns","verify_ns")})
    return dict(policies=result,denominator=full,primary=primary)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=DEST)
    p.add_argument("--run",type=Path,default=RUN)
    p.add_argument("--out",type=Path,default=DEST)
    a=p.parse_args()
    run(a.run,a.source)
    persist(a.run,a.out,"sparse")
    report=summary(a.out,a.source)
    write(a.out/"sparse.json",report)
    print(report)
