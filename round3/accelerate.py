"""Check every coefficient and influence. Repeat timing on identical inputs."""
import argparse
from ctypes import c_uint64,POINTER
from pathlib import Path
import random
from statistics import median
from time import thread_time_ns as cpu

from experiments.native import build,I,P,typed
from experiments.io import read,write,sha,stream as plain
from manyworlds.model import digest,require
from manyworlds.v3 import Model,pivotal,spectrum
from manyworlds.v3.archive import Encoder,importance
from manyworlds.v3.reverse import reverse_pivotal
from .capture import stream
from .calibrate import WEIGHTS
from .trial import RUN


class Census:
    def __init__(self):
        self.worker=build("census").mw_census
        self.worker.argtypes=[P,I,POINTER(c_uint64),I]
        self.worker.restype=I

    def prepare(self,rows):
        n=len(rows)
        require(n<=48,"48 trace maximum")
        data=[]
        for row in rows:
            if row is None:
                data.append(0)
            else:
                c,h,w=row
                require(all(type(t) is int for t in row) and 0<=c<6 and 0<=h<3 and 1<=w<64,"vote")
                data.append(64*(3*c+h)+w)
        return typed(I,data),n,(c_uint64*(7*(n+1)))()

    def call(self,prepared,reps=1):
        x,n,out=prepared
        require(self.worker(x,n,out,reps)==reps,"native census")
        return [out[i*(n+1):(i+1)*(n+1)] for i in range(7)]


def stress():
    rng=random.Random(101701)
    m=Model.read(WEIGHTS)
    engine=Census()
    states=0
    for i in range(500):
        n=(0,1,2,5,8,15,32,42,47,48)[i%10]
        owners=rng.choice((1,2,3,6))
        types=rng.choice((1,3))
        cap=rng.choice((1,2,5,63))
        rows=[(rng.randrange(owners),rng.randrange(types),rng.randint(1,cap)) if rng.random()<0.91 else None
              for j in range(n)]
        ref=spectrum(m,rows)["counts"]
        a=engine.call(engine.prepare(rows))
        require(a==ref,"census discrepancy")
        states+=7*(n+1)
    print("500 cases",states,"coefficients checked")


def source(source_name):
    if source_name=="first":
        for row in stream("test"):
            yield row["id"],row["arms"]["incident"]
    else:
        yield from plain("v3/paired/data","test")


def run(which,root,start,step):
    require(0<=start<step,"invalid shard")
    model=Model.read(WEIGHTS if which=="first" else "v3/paired/weights/deployed.json")
    require(model.rank==5 and len(model.services)==6,"native profile")
    engine=Census()
    target=root/"accelerate"
    target.mkdir(exist_ok=True,parents=True)
    signature=dict(model=model.fingerprint,implementation=sha("experiments/census.cpp"),
                   runner=sha(__file__),reverse=sha("manyworlds/v3/reverse.py"))
    for i,(key,obs) in enumerate(source(which)):
        if i%step!=start:
            continue
        out=target/(key+".json")
        if out.exists():
            data=read(out)
            require(data["id"]==key and data["binding"]==signature,"stale timing")
            continue
        enc=Encoder(model,obs)
        rows=enc.rows
        arg=engine.prepare(rows)
        check=engine.call(arg)
        durations=[]
        for j in range(5):
            t=cpu()
            counts=engine.call(arg,32)
            elapsed=cpu()-t
            durations.append(elapsed/32)
        t=cpu()
        base=spectrum(model,rows)["counts"]
        packed=cpu()-t
        require(base==counts==check,"native result differs")
        costs={}
        impact={}
        order=[("recompute",pivotal),("reverse",reverse_pivotal)]
        if i%2:
            order.reverse()
        for name,method in order:
            t=cpu()
            impact[name]=method(model,rows)
            costs[name]=cpu()-t
        require(impact["recompute"]==impact["reverse"],"pivotality differs")
        enc._values=importance(impact["reverse"])
        frame,stats=enc.build(sum(len(a)-9 for a in enc.raw)//5)
        record=dict(id=key,binding=signature,counts=digest(base),pivotal=digest(impact["reverse"]),
                    pairs=len(rows)**2,native_ns=round(median(durations),3),packed_ns=packed,
                    **costs,archive=stats["digest"])
        part=out.with_suffix(".partial")
        write(part,record)
        part.replace(out)
        if (i-start)%(48*step)==0:
            print(key,record["native_ns"],packed,costs,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("profile",choices=("first","paired","stress"))
    p.add_argument("--out",type=Path)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    a=p.parse_args()
    if a.profile=="stress":
        stress()
    else:
        run(a.profile,a.out or (RUN if a.profile=="first" else Path(".work/paired-run")),a.start,a.step)
