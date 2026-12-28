"""Replay the two external implementations on just the original incident arm."""
import argparse
from collections import Counter
from pathlib import Path
from time import thread_time_ns as clock,perf_counter_ns as wall

from experiments.io import read,sha,stream as legacy,write
from experiments.collector import replay
from experiments.unisage import LOCK,UniSage
from manyworlds.model import digest,parse,require
from round2.collector import CFG,RULE
from .capture import DATA,stream
from .trial import RUN


def sage_stamp(split):
    return dict(input=read(DATA/(split+".capture.json"))["raw_sha256"],pin=LOCK["commit"],
                reference=read("data/train.capture.json")["raw_sha256"],runner=sha(__file__),
                adapter=sha("experiments/unisage.py"))


def check_sage(row,stamp,key):
    require(row["stamp"]==stamp and row["id"]==key and sorted(row["order"])==list(range(48))
            and row["ns"]>0 and row["wall_ns"]>0,"wrong UniSage ranking")


def sage(split,folder,limit,start,step):
    require(0<=start<step,"invalid shard")
    stamp=sage_stamp(split)
    root=folder/"sage"
    root.mkdir(parents=True,exist_ok=True)
    engine=None
    for i,row in enumerate(stream(split)):
        if limit is not None and i>=limit:
            break
        if i%step!=start:
            continue
        key=row["id"]
        path=root/(key+".json")
        if path.exists():
            check_sage(read(path),stamp,key)
            continue
        if engine is None:
            t=wall()
            ref=next(legacy("data","train"))[1]
            engine=UniSage(ref)
            setup=wall()-t
        t=wall()
        tic=clock()
        order,detail=engine.order(row["arms"]["incident"])
        ns=clock()-tic
        elapsed=wall()-t
        result=dict(id=key,stamp=stamp,order=order,detail=detail,setup_wall_ns=setup,ns=ns,wall_ns=elapsed)
        check_sage(result,stamp,key)
        tmp=path.with_suffix(".partial")
        write(tmp,result)
        tmp.replace(path)
        if (i-start)%(step*12)==0:
            print(key,ns/1e6,"CPU ms",flush=True)


def collector(binary,split,folder):
    from itertools import islice
    gen=stream(split)
    parts=folder/"collector"
    parts.mkdir(exist_ok=True,parents=True)
    config=read(RULE)
    stamp=dict(input=read(DATA/(split+".capture.json"))["raw_sha256"],
               config=sha(CFG),rule=sha(RULE),binary=sha(binary),adapter=sha("experiments/collector.py"))
    kept={}
    totals=Counter()
    while True:
        group=list(islice(gen,48))
        if not group:
            break
        out=parts/(group[0]["id"]+".json")
        if not out.exists():
            tmp=out.with_suffix(".partial")
            replay(binary,CFG,config,[x for r in group for x in r["arms"]["incident"]],tmp,timeout=900)
            report=read(tmp)
            write(tmp,dict(report,stamp=stamp))
            tmp.replace(out)
        report=read(out)
        require(report["stamp"]==stamp and not report["mismatches"] and report["config_sha256"]==stamp["config"]
                and report["observations"]==48*len(group),"collector replay")
        ids=set(report["selected_ids"])
        selected=0
        for r in group:
            a=[i for i,o in enumerate(r["arms"]["incident"]) if parse(o)[0] in ids]
            kept[r["id"]]=a
            selected+=len(a)
        require(selected==len(ids)==report["traces"],"unmatched Collector output")
        totals.update({k:report[k] for k in ("observations","traces","spans","logs","staged","mismatches")})
        print(len(kept),dict(totals),flush=True)
    require(len(kept)==read(DATA/(split+".capture.json"))["windows"],"partial replay")
    write(folder/"collector.json",dict(stamp=stamp,version=report["collector"],totals=dict(totals),
                                       windows=len(kept),keep_sha256=digest(kept)))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("command",choices=("sage","collector"))
    ap.add_argument("--binary",type=Path)
    ap.add_argument("--split",choices=("test","cal"),default="test")
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--max",type=int)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    a=ap.parse_args()
    if a.command=="sage":
        sage(a.split,a.out,a.max,a.start,a.step)
    else:
        if not a.binary:
            ap.error("--binary required")
        collector(a.binary,a.split,a.out)
