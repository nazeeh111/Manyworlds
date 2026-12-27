"""Supplementary thread-CPU measurement to distinguish host pauses from work.

The primary trial is frozen. This run time-slices the same kernels using an
additional clock, over all full windows and their verified minimum archives.
"""
import argparse
import ctypes as ct
from pathlib import Path
import random
import statistics
from time import thread_time_ns, get_clock_info

from experiments.io import stream, write
from experiments.native import I,D
from manyworlds.v2.model import Model
from .challenge import DATA, WEIGHTS
from .native import Kernel, MODES, parameters
from .records import DEST, archived, ensure
from .report import times


def compare(kernel,model,rows,answer,rng,reps):
    args=parameters(model,rows)
    ret,wall=I(),D()
    er,tm=ct.byref(ret),ct.byref(wall)
    samples={name:[] for name in MODES}
    order=list(range(len(MODES)))
    rng.shuffle(order)
    for mode in order:
        ensure(kernel.bench(*args,mode,1,er,tm)==answer,"bad warmup")
    # One full Latin square per incident, starting in a random order.
    for first in range(len(order)):
        for mode in order[first:]+order[:first]:
            start=thread_time_ns()
            total=kernel.bench(*args,mode,reps,er,tm)
            elapsed=thread_time_ns()-start
            ensure(total==answer*reps and ret.value==answer,"kernel result changed")
            samples[MODES[mode]].append(elapsed/reps)
    return {k:round(statistics.median(v),3) for k,v in samples.items()}


def run(dest,reps):
    ensure(1<=reps<=10000,"invalid repetitions")
    model=Model.read(WEIGHTS)
    kernel=Kernel()
    rng=random.Random(132208)
    rows=[]
    for i,((key,obs),q) in enumerate(zip(stream(DATA,"test"),archived(DEST,"checks"),strict=True)):
        ensure(key==q["id"],"missing case")
        ballots=model.encode(obs)[1]
        keep=q["receipt"]["kept"]
        answer=q["proof"]["certified_through"]+1
        item={"id":key}
        for label in (("full","archive") if i%2==0 else ("archive","full")):
            values=ballots if label=="full" else [ballots[j] for j in keep]
            item[label]=compare(kernel,model,values,answer,rng,reps)
        if i%48==0:
            print(key,item,flush=True)
        rows.append(item)
    summary={group:{name:times(r[group][name] for r in rows) for name in MODES} for group in ("full","archive")}
    time=get_clock_info("thread_time")
    meta=dict(source=time.implementation,resolution=time.resolution,unit="ns",
              median_clock_ns=statistics.median(abs(thread_time_ns()-thread_time_ns()) for _ in range(200)))
    output=dict(samples_ns=rows,summary_us=summary,clock=meta,rounds=len(MODES),reps=reps,seed=132208)
    write(dest,output)
    print(summary,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path(".work/v2-cpu.json"))
    ap.add_argument("--reps",type=int,default=64)
    args=ap.parse_args()
    run(args.out,args.reps)
