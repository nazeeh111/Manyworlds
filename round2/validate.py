"""Rebuild intervention schedules and inspect all OTLP linkages."""
import argparse
from collections import Counter
from pathlib import Path
import random

from experiments.capture import KINDS, N, ROUTES, SERVICES, schedule
from experiments.challenge import require
from experiments.io import labels, read, sha, stream, write
from manyworlds.model import parse, records, wire_size
from .capture import OUTPUT, STRATA, disturb


def expected(split):
    # Reconstruct the RNG stream independently of timing, PID and trace IDs.
    seed,groups=STRATA[split]
    seed_stream=random.Random(seed)
    separate=random.Random(seed+1)
    def request(shift):
        seed_stream.randrange(512)
        seed_stream.randint(1,30 if shift else 15)
    for _ in range(12):
        request(False)
    for group,number in groups:
        deck=[]
        for _ in range(number):
            if not deck:
                deck=[(s,k) for s in SERVICES for k in KINDS]
                seed_stream.shuffle(deck)
            target,kind=deck.pop()
            shift=group!="ordinary"
            if split=="test" and shift and kind=="compute":
                kind="scan"
            paths,tasks,ids=schedule(seed_stream,N,target,kind,shift)
            truth={"service":target,"type":kind,"stratum":group,"injected_indices":ids}
            if group=="overlap":
                truth["secondary"]=disturb(paths,tasks,target,ids,separate)
                require(len(truth["secondary"]["indices"])<len(ids),"secondary must be smaller")
            for _ in paths:
                request(shift)
            yield truth,paths,tasks


def verify_stream(split,seen):
    manifest=read(OUTPUT/(split+".capture.json"))
    assignments=labels(OUTPUT,split)
    totals,windows=Counter(),Counter()
    for i,((key,obs),(truth,paths,tasks)) in enumerate(zip(stream(OUTPUT,split),expected(split),strict=True)):
        require(key==f"{split}-{i:04d}" and len(obs)==N and assignments[key]==truth,"assignment mismatch")
        windows[truth["stratum"]]+=1
        for o,route,operations in zip(obs,paths,tasks,strict=True):
            tid,spans,logs=parse(o)
            require(tid not in seen,"duplicate trace ID")
            seen.add(tid)
            require([s for s,_,_ in spans]==[*ROUTES[route],"gateway"],"call graph")
            raw=list(records(o["traces"],"traces"))
            root=raw[-1][1]
            require(root["name"]==route and not root.get("parentSpanId"),"gateway route")
            gateway_status=1
            for name,row in raw[:-1]:
                require(row["parentSpanId"]==root["spanId"] and row["name"]=="serve","worker")
                mode=operations.get(name,("ok",0))[0]
                status=2 if mode=="reject" else 1
                gateway_status=max(gateway_status,status)
                if "status" in row:
                    require(row["status"]["code"]==status,"worker status")
                else:
                    require(truth["stratum"]=="loss","unexpected status loss")
                    totals["missing_status"]+=1
                expected_severity=17 if mode=="reject" else 13 if mode=="retry" else 0
                actual=dict(logs).get(name,0)
                if expected_severity!=actual:
                    require(truth["stratum"]=="loss" and actual==0,"unexpected log loss")
                    totals["missing_worker_logs"]+=1
            require(root["status"]["code"]==gateway_status and
                    dict(logs).get("gateway")== (17 if gateway_status==2 else 9),"gateway status")
            totals.update(traces=1,spans=len(spans),logs=len(logs),bytes=wire_size(o))
    require(sum(windows.values())==manifest["count"]==len(assignments),"incident count")
    return dict(windows=dict(windows),**totals)


def run(later):
    seen=set()
    for split in ("train","dev","test"):
        for _,obs in stream("data",split):
            for o in obs:
                seen.add(o["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"])
    result={"prior_ids":len(seen),"splits":{}}
    for split in (["train","dev","test"] if later else ["train","dev"]):
        result["splits"][split]=verify_stream(split,seen)
        print(split,result["splits"][split],flush=True)
    result["unique_trace_ids"]=len(seen)
    if later:
        from .freeze import verify
        verify()
        result["commitment"]=sha(OUTPUT/"freeze.json")
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--before-test",action="store_true")
    ap.add_argument("--out",type=Path,default=Path(".work/v2-validation.json"))
    args=ap.parse_args()
    write(args.out,run(not args.before_test))
