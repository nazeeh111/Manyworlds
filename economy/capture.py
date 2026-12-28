"""Independent, time-ordered test of verifier-cost training."""
import argparse
from collections import Counter
import gzip
from pathlib import Path
import random
import time

from experiments.capture import KINDS,ROUTES,SERVICES,Store,schedule
from experiments.io import stream,sha,write,read,labels
from manyworlds.model import canonical,digest,parse,require,records,wire_size
from paired.trial import FOLDER
from round2.capture import disturb
from round3.capture import STRATA,mask,visibility,stream as triplets
from .inputs import HOLDOUT

GROUPS=(*STRATA,"weak")
SIZE=120
COUNT=len(GROUPS)*SIZE


def plans(smoke=False):
    rng=random.Random(631119 if smoke else 20377915)
    orders=[]
    for group in GROUPS:
        deck=[]
        for i in range(2 if smoke else SIZE):
            if not deck:
                deck=[(s,k) for s in SERVICES for k in KINDS]
                rng.shuffle(deck)
            service,kind=deck.pop()
            shift=group!="ordinary"
            if shift and kind=="compute":
                kind="scan"
            routes,tasks,indices=schedule(rng,48,service,kind,shift)
            if group=="weak":
                for j in indices:
                    job,us=tasks[j][service]
                    tasks[j][service]=(job,(us+2)//3)
            truth=dict(service=service,type=kind,stratum=group,injected_indices=indices)
            if group=="overlap":
                truth["secondary"]=disturb(routes,tasks,service,indices,rng)
            seeds=[(rng.getrandbits(64),rng.getrandbits(64)) for _ in routes]
            truth["plan"]=digest([routes,tasks,seeds])
            orders.append((routes,tasks,seeds,truth))
    rng.shuffle(orders)
    for i,item in enumerate(orders):
        yield (f"test-{i:04d}",*item)


def acquire(folder,smoke):
    if not smoke:
        from .freeze import verify
        verify(True)
    folder.mkdir(exist_ok=True,parents=True)
    require((not smoke or folder.resolve()!=HOLDOUT.resolve()) and not any(folder.glob("test.*")),"use empty folder")
    tmp=folder/"test.jsonl.gz.partial"
    y={}
    now=time.time_ns()
    with Store() as app,tmp.open("xb") as f,gzip.GzipFile(fileobj=f,filename="",mode="wb",mtime=0,compresslevel=5) as stream_out:
        rng=random.Random(51)
        for _ in range(16):
            app.request("confirm",{},rng,False)
        for key,routes,tasks,seeds,record in plans(smoke):
            obs=[]
            group=record["stratum"]
            for route,assign,(request_seed,loss) in zip(routes,tasks,seeds,strict=True):
                item=app.request(route,assign,random.Random(request_seed),group!="ordinary")
                if group=="loss":
                    mask(item,loss)
                obs.append(item)
            stream_out.write(canonical(dict(id=key,observations=obs))+b"\n")
            y[key]=record
            if len(y)%40==0:
                print(len(y),"new executions",flush=True)
    raw=folder/"test.jsonl.gz"
    tmp.rename(raw)
    write(folder/"test.labels.json",y)
    row=dict(start_ns=now,end_ns=time.time_ns(),smoke=smoke,windows=len(y),capture=sha(__file__),
             raw_sha256=sha(raw),labels_sha256=sha(folder/"test.labels.json"))
    write(folder/"test.capture.json",row)
    print(row,flush=True)


def validate(folder=HOLDOUT):
    stamp=read(folder/"test.capture.json")
    require(stamp["capture"]==sha(__file__),"acquisition identity")
    seen=set()
    def include(obs):
        for item in obs:
            seen.add(item["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"])
    if not stamp["smoke"]:
        for prior in ("data","v2/data",FOLDER):
            for split in (("test",) if prior==FOLDER else ("train","dev","test")):
                for _,inc in stream(prior,split):
                    include(inc)
        for split in ("cal","test"):
            for r in triplets(split):
                for inc in r["arms"].values():
                    include(inc)
    previous=len(seen)
    y=labels(folder,"test")
    clock=stamp["start_ns"]
    groups=Counter()
    balance=Counter()
    stats=Counter()
    for (key,obs),(case,routes,actions,seeds,truth) in zip(stream(folder,"test"),plans(stamp["smoke"]),strict=True):
        require(key==case and y[key]==truth and len(obs)==48,"plan")
        group=truth["stratum"]
        groups[group]+=1
        balance[group,truth["service"],truth["type"]]+=1
        for position,(item,route,assign,(req,loss)) in enumerate(zip(obs,routes,actions,seeds,strict=True)):
            tid,spans,logs=parse(item)
            require(tid not in seen,"reused trace ID")
            seen.add(tid)
            calls=list(records(item["traces"],"traces"))
            gateway=calls[-1][1]
            require([k for k,x in calls]==[*ROUTES[route],"gateway"] and gateway["name"]==route and
                    clock<=int(gateway["startTimeUnixNano"]),"route or timing")
            clock=int(gateway["endTimeUnixNano"])
            expected={}
            flags=visibility(loss) if group=="loss" else {}
            failed=False
            for s,x in calls[:-1]:
                job=assign.get(s,("ok",0))[0]
                error=job=="reject"
                failed|=error
                hide_status,hide_log=flags.get(s,(False,False))
                require(x["parentSpanId"]==gateway["spanId"] and x["name"]=="serve" and
                        int(gateway["startTimeUnixNano"])<=int(x["startTimeUnixNano"])<=int(x["endTimeUnixNano"])<=clock
                        and ("status" not in x)==hide_status and (hide_status or x["status"]["code"]==1+error),
                        "worker event")
                if job in ("reject","retry") and not hide_log:
                    expected[s]=17 if error else 13
            expected["gateway"]=17 if failed else 9
            require(gateway["status"]["code"]==1+failed and len(logs)==len(expected) and dict(logs)==expected,"logs")
            stats.update(traces=1,spans=len(spans),logs=len(logs),bytes=wire_size(item))
    require(stamp["end_ns"]>=clock and groups==Counter({s:2 if stamp["smoke"] else SIZE for s in GROUPS})
            and stamp["windows"]==len(y)==sum(groups.values()) and len(seen)-previous==48*len(y),"incomplete")
    if not stamp["smoke"]:
        require(len(balance)==120 and set(balance.values())=={5},"unbalanced strata")
    return dict(previous_ids=previous,unique=len(seen)-previous,windows=groups,totals=stats,input=stamp["raw_sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--smoke",type=Path)
    p.add_argument("--validate",action="store_true")
    a=p.parse_args()
    folder=a.smoke or HOLDOUT
    if not a.validate:
        acquire(folder,bool(a.smoke))
    result=validate(folder)
    write(folder/"validation.json",result)
    print(result)
