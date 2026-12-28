"""Post-study hard gzip budgets against actual Collector protobuf payloads."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import thread_time_ns as cpu
import zlib
import gzip

import check_v3
from experiments.io import read,write,sha,labels
from experiments.policies import priority_tail
from manyworlds.model import parse,require,digest
from manyworlds.v3 import Model
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.compressed import budgeted,compress,order
from round2.report import times
from round3.native import Batch
from round3.retention import matrix,differences,predict
from .report import DEST,archived,persist
from .transcode import FOLDER_WIRE,batches,index
from .trial import RUN,WEIGHTS,FOLDER


def charge(t,l,keep):
    if not keep:
        return 0
    return sum(len(compress(b"".join(signal[i] for i in keep))) for signal in (t,l))


def greedy(t,l,ranking,cap):
    keep=[]
    for i in ranking:
        candidate=sorted(keep+[i])
        if charge(t,l,candidate)<=cap:
            keep=candidate
    return keep


def assess(spec,m,batch,obs,stored,t,l,wire):
    enc=Encoder(m,obs)
    data=[t[name] for name in enc.ids]
    logs=[l[name] for name in enc.ids]
    total=charge(data,logs,range(48))
    require(total==wire["methods"]["full"]["gzip"],"different compressed denominator")
    base=matrix(batch,enc.rows)
    output={}
    rankings=dict(uniform=sorted(range(48),key=lambda j:enc.ids[j]),
                  tail=priority_tail([parse(o) for o in obs]),unisage=stored["sage"]["order"],
                  pivotal=order(enc,"pivotal"))
    for pct in (10,20):
        cap=total*pct//100
        for k in ("uniform","tail","unisage","pivotal","index"):
            name=k+"_"+str(pct)
            start=cpu()
            if k=="index":
                frame,r=budgeted(enc,cap)
                ns=cpu()-start
                if frame is None:
                    output[name]=dict(cap=cap,status="unresolved",required=r["required"])
                    continue
                keep=r["kept"]
                raw=gzip.decompress(frame)
                rows,stored_ids=check_v3.read_frame(spec,obs,raw)
                require(stored_ids==keep and rows==enc.rows and decode(m,raw)[2]==rows,"gzip archive")
                size=len(frame)
                stamp=sha256(frame).hexdigest()
                final=base
            else:
                keep=greedy(data,logs,rankings[k],cap)
                ns=cpu()-start
                rows=[check_v3.cast(spec,obs[j]) for j in keep]
                size=charge(data,logs,keep)
                stamp=None
                final=matrix(batch,[v if i in keep else None for i,v in enumerate(enc.rows)])
            require(size<=cap,"hard byte cap")
            info=predict(m,rows)
            require((None if final[0] is None else m.services[final[0]])==info["label"],"label check")
            output[name]=dict(status="complete",bytes=size,cap=cap,keep=keep,index=stamp,
                              changes=sum(differences(base,final)),loop_ns=ns,**info)
    return dict(denominator=total,policies=output)


def calculate(folder,out,source):
    model=Model.read(WEIGHTS)
    spec=read(WEIGHTS)
    batch=Batch(model)
    root=out/"compressed"
    root.mkdir(exist_ok=True,parents=True)
    records=archived(source,"retention")
    prices=archived(source,"wire")
    stamp=dict(code=sha(__file__),engine=sha("manyworlds/v3/compressed.py"),weights=sha(WEIGHTS),
               wire=sha(source/"wire.jsonl.gz"),selections=sha(source/"retention.jsonl.gz"),
               gzip=zlib.ZLIB_RUNTIME_VERSION)
    for first,cases,units in batches():
        t,l=[index(folder/first,k,units) for k in ("traces","logs")]
        for key,obs in cases:
            r=next(records)
            w=next(prices)
            require(key==r["id"]==w["id"] and digest(obs)==w["incident"],"binding")
            path=root/(key+".json")
            if path.exists():
                old=read(path)
                require(old["stamp"]==stamp and old["id"]==key,"stale compressed run")
                continue
            q={} if r["control"] else assess(spec,model,batch,obs,r,t,l,w)
            tmp=path.with_suffix(".partial")
            write(tmp,dict(id=key,stamp=stamp,**q))
            tmp.replace(path)
        print(first,flush=True)


def summary(dest,original):
    reports={}
    truth=labels(FOLDER,"test")
    total=injected=0
    for q,a,w in zip(archived(dest,"compressed"),archived(original,"diagnosis"),archived(original,"wire"),strict=True):
        y=truth[q["id"]]
        require(q["stamp"]["engine"]==sha("manyworlds/v3/compressed.py") and
                q["stamp"]["code"]==sha(__file__),"compressed policy binding")
        if y["service"] is None:
            require("policies" not in q,"control in policy results")
            continue
        require(q["denominator"]==w["methods"]["full"]["gzip"] and len(q["policies"])==10,"charged bytes")
        total+=q["denominator"]
        injected+=len(y["injected_indices"])
        for name,r in q["policies"].items():
            require(r["cap"]==q["denominator"]*int(name.split("_")[-1])//100,"budget")
            z=reports.setdefault(name,Counter())
            z["n"]+=1
            if r["status"]=="unresolved":
                require(name.startswith("index") and r["required"]>r["cap"],"infeasible budget")
                z["unresolved"]+=1
                continue
            require(0<=r["bytes"]<=r["cap"] and r["keep"]==sorted(set(r["keep"])),"file cap")
            correct=r["label"]==y["service"]
            if name.startswith("index"):
                require(not r["changes"] and r["scores"]==a["result"]["scores"] and
                        r["depth"]==a["result"]["depth"],"score archive")
            z.update(bytes=r["bytes"],traces=len(r["keep"]),correct=correct,
                     injected=len(set(r["keep"])&set(y["injected_indices"])),changed=r["changes"],
                     unsupported=r["label"] is None,stable_wrong=r["stable"] and not correct,
                     stable_correct=r["stable"] and correct)
    for name,z in reports.items():
        require(z["n"]==768,"missing incident")
        z["completed"]=z["n"]-z["unresolved"]
        z["share"]=round(100*z["bytes"]/total,5) if z["completed"]==z["n"] else None
        z["recall"]=round(100*z["injected"]/injected,5)
    return dict(full_gzip=total,injected=injected,policies={k:dict(v) for k,v in reports.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--staging",type=Path,default=FOLDER_WIRE)
    p.add_argument("--run",type=Path,default=RUN)
    p.add_argument("--original",type=Path,default=DEST)
    p.add_argument("--out",type=Path,default=DEST)
    a=p.parse_args()
    calculate(a.staging,a.run,a.original)
    persist(a.run,a.out,"compressed")
    overview=summary(a.out,a.original)
    write(a.out/"compressed.json",overview)
    print(overview)
