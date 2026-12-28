"""Verify schedules, arm order, masks, labels, timing, worker and OTLP identities."""
from collections import Counter
import argparse
from pathlib import Path
from experiments.capture import ROUTES, SERVICES, N, KINDS
from experiments.io import stream as past,read,sha,labels,write
from manyworlds.model import parse,records,wire_size,require
from .capture import ARMS,STRATA,design,DATA,stream,SIZES,visibility


def run(split):
    m=read(DATA/(split+".capture.json"))
    require(m["capture"]==sha("round3/capture.py") and m["workers"]==sha("experiments/capture.py")
            and m["noise"]==sha("round2/capture.py") and not m["smoke"],"capture binding")
    seen=set()
    # Include all earlier full, training, development and calibration observations.
    for directory in ("data","v2/data"):
        for which in ("train","dev","test"):
            for _,obs in past(directory,which):
                for o in obs:
                    seen.add(o["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"])
    if split=="test":
        for r in stream("cal"):
            for arm in ARMS:
                for o in r["arms"][arm]:
                    seen.add(o["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"])
    prior=len(seen)
    y=labels(DATA,split)
    counts=Counter()
    balance=Counter()
    totals={arm:Counter() for arm in ARMS}
    latest=0
    for j,(row,planned) in enumerate(zip(stream(split),design(split),strict=True)):
        key,routes,calls,truth,orders=planned
        require(key==row["id"] and y[key]==truth and set(row["arms"])==set(ARMS),"assignment binding")
        require(latest<=row["start_ns"]<=row["end_ns"],"clock")
        if not j:
            require(row["start_ns"]==m["start_ns"],"clock start")
        group=truth["stratum"]
        balance[group,truth["service"],truth["type"]]+=1
        counts[group]+=1
        latest=row["start_ns"]
        for a in ARMS:
            require(len(row["arms"][a])==N,"incomplete arm")
        for i,(route,call,order) in enumerate(zip(routes,calls,orders,strict=True)):
            flags=visibility(order["loss"]) if group=="loss" else {}
            for arm in order["order"]:
                obs=row["arms"][arm][i]
                tid,workers,logs=parse(obs)
                require(tid not in seen,"trace ID reused")
                seen.add(tid)
                spans=list(records(obs["traces"],"traces"))
                require([s for s,t in spans]==list(ROUTES[route])+["gateway"],"topology")
                gateway=spans[-1][1]
                require(gateway["name"]==route and not gateway.get("parentSpanId") and
                        latest<=int(gateway["startTimeUnixNano"]),"request sequence")
                latest=int(gateway["endTimeUnixNano"])
                failed=False
                expected={}
                for s,t in spans[:-1]:
                    replayed=arm=="repair" and s==truth["service"] and i in truth["injected_indices"]
                    action="ok" if replayed else call.get(s,("ok",0))[0]
                    rejected=action=="reject"
                    failed|=rejected
                    require(t["parentSpanId"]==gateway["spanId"] and t["name"]=="serve","wrong parent")
                    require(int(gateway["startTimeUnixNano"])<=int(t["startTimeUnixNano"])<=
                            int(t["endTimeUnixNano"])<=latest,"worker clock")
                    hide_status,hide_log=flags.get(s,(False,False))
                    require(("status" not in t)==hide_status and (hide_status or
                            t["status"]["code"]==1+int(rejected)),"status schedule")
                    if action in ("reject","retry") and not hide_log:
                        expected[s]=17 if rejected else 13
                expected["gateway"]=17 if failed else 9
                require(dict(logs)==expected and len(logs)==len(expected) and
                        gateway["status"]["code"]==1+int(failed),"log schedule")
                totals[arm].update(traces=1,spans=len(workers),logs=len(logs),bytes=wire_size(obs))
        require(latest<=row["end_ns"],"last request")
        latest=row["end_ns"]
        if (j+1)%48==0:
            print("validated",j+1,"triples",flush=True)
    require(latest==m["end_ns"] and len(y)==m["windows"]==sum(counts.values()),"clock end or missing cases")
    require(len(seen)-prior==m["traces"] and counts==Counter({k:SIZES[split] for k in STRATA}),"split size")
    require(len(balance)==len(STRATA)*len(SERVICES)*len(KINDS) and
            set(balance.values())=={SIZES[split]//24},"stratum balance")
    return dict(split=split,prior=prior,windows=counts,totals=totals,unique=len(seen)-prior,
                arms_in_order=True,labels=m["labels_sha256"],inputs=m["raw_sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=("cal","test"))
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=run(a.split)
    write(a.out,result)
    print(result)
