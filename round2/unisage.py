"""Reuse the pinned UniSage adapter on new predeclared Relay windows."""
import argparse
import os
from pathlib import Path
from time import perf_counter_ns as clock

from experiments.io import read, sha, stream, write
from experiments.unisage import LOCK, UniSage


def identity(folder,split):
    return dict(input=read(folder/(split+".capture.json"))["raw_sha256"],
                reference=read("data/train.capture.json")["raw_sha256"],pin=LOCK["commit"],
                adapter=sha("experiments/unisage.py"),runner=sha(__file__))


def validate(result,stamp,key):
    if (result["id"]!=key or any(result[k]!=v for k,v in stamp.items()) or
            sorted(result["order"])!=list(range(48)) or result["ns"]<=0):
        raise ValueError("invalid ranking for "+key)


def run(split,out,start,step,maximum):
    folder=Path("v2/data")
    stamp=identity(folder,split)
    if not 0<=start<step:
        raise ValueError("inconsistent shard")
    out.mkdir(exist_ok=True,parents=True)
    sampler=None
    pending=0
    for i,(key,obs) in enumerate(stream(folder,split)):
        if maximum and i>=maximum:
            break
        if i%step!=start:
            continue
        path=out/(key+".json")
        if path.exists():
            validate(read(path),stamp,key)
            continue
        if sampler is None:
            t=clock()
            tag,ref=next(stream("data","train"))
            if tag!="reference":
                raise ValueError("missing fixed reference")
            sampler=UniSage(ref)
            setup=clock()-t
            print("UniSage ready",setup/1e9,flush=True)
        t=clock()
        order,detail=sampler.order(obs)
        elapsed=clock()-t
        record=dict(**stamp,id=key,ns=elapsed,order=order,detail=detail,setup_ns=setup)
        validate(record,stamp,key)
        part=path.with_suffix(".partial")
        write(part,record)
        os.replace(part,path)
        pending+=1
        if pending==1 or pending%12==0:
            print(key,elapsed/1e6,"ms",pending,"new windows",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path(".work/v2-run/sage"))
    ap.add_argument("--split",choices=["test","dev"],default="test")
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    ap.add_argument("--max",type=int)
    a=ap.parse_args()
    run(a.split,a.out,a.start,a.step,a.max)
