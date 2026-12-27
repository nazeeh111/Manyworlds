"""Supplementary, order-balanced thread CPU check for the pair kernels.

The recorded elapsed benchmark came from a shared machine. This one excludes
descheduled time and amortizes the ctypes call, including local scratch setup.
"""
import argparse
import ctypes as ct
from pathlib import Path
import random
from statistics import median
from time import thread_time_ns
from manyworlds.model import Model
from .io import stream,write
from .native import Kernel,parameters,MODES,I,D
from .receipts import archived


def run(out):
    model=Model.read("weights/joint.json")
    kernel=Kernel()
    repeats=40
    clock_overhead=median([abs(thread_time_ns()-thread_time_ns()) for _ in range(100)])
    results=[]
    orders=[[((j+i)%len(MODES)) for j in range(len(MODES))] for i in range(len(MODES))]
    rng=random.Random(710)
    for i,((key,obs),record) in enumerate(zip(stream("data","test"),archived("results","checks"),strict=True)):
        if key!=record["id"]:
            raise ValueError("misaligned data")
        answer=len(record["proof"]["delete"]) or 3
        values=model.encode(obs)[1]
        args=parameters(values,len(model.services),model.rank)
        result,ns=I(),D()
        er,tm=ct.byref(result),ct.byref(ns)
        times={k:[] for k in MODES}
        for m in range(len(MODES)):
            if kernel.bench(*args,m,1,er,tm)!=answer:
                raise ValueError("warmup discrepancy")
        rng.shuffle(orders)
        for order in orders:
            for m in order:
                start=thread_time_ns()
                total=kernel.bench(*args,m,repeats,er,tm)
                cpu=thread_time_ns()-start
                if result.value!=answer or total!=answer*repeats:
                    raise ValueError("kernel discrepancy")
                times[MODES[m]].append(cpu/repeats/1000)
        results.append({"id":key,"us":{k:round(median(v),4) for k,v in times.items()}})
        if i%64==0:
            print(key,results[-1],flush=True)
    p50={name:round(median(row["us"][name] for row in results),4) for name in MODES}
    print("p50",p50,flush=True)
    write(out,dict(clock="thread_time_ns",clock_overhead_ns=clock_overhead,repetitions=repeats,
                   rounds=len(orders),p50_us=p50,cases=results))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path("results/cpu.json"))
    run(ap.parse_args().out)
