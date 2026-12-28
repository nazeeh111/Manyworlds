"""Fresh blinded replication. The complete plan is generated before any requests."""
from collections import Counter
from pathlib import Path
import argparse
import gzip
import random
import time

from experiments.capture import SERVICES, KINDS, ROUTES, Store, schedule
from experiments.io import read,stream,sha,labels,write
from manyworlds.model import canonical,digest,require,parse,records,wire_size
from round2.capture import disturb
from round3.capture import mask,visibility,STRATA
ROOT=Path("v3/paired")

FOLDER=ROOT/"data"
SEED=8137291
SIZE=192
POSITIVE=768
WINDOWS=960


def plans(smoke=False):
    rng=random.Random(SEED if not smoke else 930143)
    bank=[]
    for group in (*STRATA,"control"):
        deck=[]
        for j in range(2 if smoke else SIZE):
            if not deck:
                deck=[(s,k) for s in SERVICES for k in KINDS]
                rng.shuffle(deck)
            target,kind=deck.pop()
            if group=="control":
                target,kind=None,None
            shift=group!="ordinary"
            if shift and kind=="compute":
                kind="scan"
            paths,tasks,indices=schedule(rng,48,target,kind,shift)
            y=dict(stratum=group,service=target,type=kind,injected_indices=indices)
            if group=="overlap":
                y["secondary"]=disturb(paths,tasks,target,indices,rng)
            seeds=[(rng.getrandbits(64),rng.getrandbits(64)) for _ in paths]
            # Half the no-primary controls see the same alert masking as the loss stratum.
            y["masked"]=group=="loss" or (group=="control" and j%2==1)
            y["plan"]=digest([paths,tasks,seeds])
            bank.append((paths,tasks,seeds,y))
    rng.shuffle(bank)
    for i,p in enumerate(bank):
        yield (f"test-{i:04d}",*p)


def capture(folder,smoke):
    if not smoke:
        from .freeze import verify
        verify(before=True)
    require(not smoke or folder.resolve()!=FOLDER.resolve(),"smoke destination")
    folder.mkdir(exist_ok=True,parents=True)
    require(not any(folder.glob("test.*")),"use a separate output")
    start=time.time_ns()
    pending=folder/"test.jsonl.gz.partial"
    y={}
    with Store() as app,pending.open("xb") as f,gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0,compresslevel=5) as out:
        rng=random.Random(18)
        for _ in range(16):
            app.request("confirm",{},rng,False)
        for key,paths,tasks,seeds,truth in plans(smoke):
            obs=[]
            for path,assign,(req,loss) in zip(paths,tasks,seeds,strict=True):
                item=app.request(path,assign,random.Random(req),truth["stratum"]!="ordinary")
                if truth["masked"]:
                    mask(item,loss)
                obs.append(item)
            out.write(canonical(dict(id=key,observations=obs))+b"\n")
            y[key]=truth
            if len(y)%48==0:
                print(len(y),"fresh windows",flush=True)
    raw=folder/"test.jsonl.gz"
    pending.rename(raw)
    write(folder/"test.labels.json",y)
    meta=dict(start_ns=start,end_ns=time.time_ns(),generator=sha(__file__),windows=len(y),smoke=smoke,
              workers=sha("experiments/capture.py"),labels_sha256=sha(folder/"test.labels.json"),
              raw_sha256=sha(raw))
    write(folder/"test.capture.json",meta)
    print(meta,flush=True)


def validate(folder=FOLDER):
    m=read(folder/"test.capture.json")
    require(m["generator"]==sha(__file__) and m["workers"]==sha("experiments/capture.py"),"worker identity")
    seen=set()
    if not m["smoke"]:
        from round3.capture import stream as prior
        for path in ("data","v2/data"):
            for split in ("train","dev","test"):
                for _,obs in stream(path,split):
                    for x in obs:
                        seen.add(x["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"])
        for split in ("cal","test"):
            for case in prior(split):
                for obs in case["arms"].values():
                    for x in obs:
                        seen.add(x["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"])
    old=len(seen)
    truth=labels(folder,"test")
    totals=Counter()
    strata=Counter()
    previous=m["start_ns"]
    for record,plan in zip(stream(folder,"test"),plans(m["smoke"]),strict=True):
        name,obs=record
        key,route,tasks,seeds,y=plan
        require(key==name and truth[key]==y and len(obs)==48,"plan")
        strata[y["stratum"]]+=1
        for j,x in enumerate(obs):
            tid,spans,logs=parse(x)
            require(tid not in seen,"ID crossover")
            seen.add(tid)
            flags=visibility(seeds[j][1]) if y["masked"] else {}
            raw=list(records(x["traces"],"traces"))
            require([s for s,t in raw]==list(ROUTES[route[j]])+["gateway"],"worker order")
            root=raw[-1][1]
            require(root["name"]==route[j] and int(root["startTimeUnixNano"])>=previous,"route/time")
            previous=int(root["endTimeUnixNano"])
            error=False
            expected={}
            for s,row in raw[:-1]:
                mode=tasks[j].get(s,("ok",0))[0]
                a,b=flags.get(s,(False,False))
                failed=mode=="reject"
                error|=failed
                require(row["parentSpanId"]==root["spanId"] and row["name"]=="serve" and
                        int(root["startTimeUnixNano"])<=int(row["startTimeUnixNano"])<=
                        int(row["endTimeUnixNano"])<=previous,"span linkage")
                require(("status" not in row)==a and (a or row["status"]["code"]==1+int(failed)),"status")
                if mode in ("reject","retry") and not b:
                    expected[s]=17 if failed else 13
            expected["gateway"]=17 if error else 9
            require(root["status"]["code"]==1+int(error) and expected==dict(logs) and len(expected)==len(logs),"logs")
            totals.update(traces=1,spans=len(spans),logs=len(logs),bytes=wire_size(x))
    require(previous<=m["end_ns"] and len(seen)-old==m["windows"]*48 and
            set(strata)==set((*STRATA,"control")) and set(strata.values())=={2 if m["smoke"] else SIZE},"coverage")
    return dict(previous_ids=old,unique=len(seen)-old,totals=totals,strata=strata,input=m["raw_sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=FOLDER)
    p.add_argument("--smoke",action="store_true")
    p.add_argument("--check-only",action="store_true")
    a=p.parse_args()
    if not a.check_only:
        capture(a.out,a.smoke)
    q=validate(a.out)
    write(a.out/"validation.json",q)
    print(q)
