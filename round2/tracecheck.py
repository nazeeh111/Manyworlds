"""Exhaust all external masks on fixed calibrated features, in a second implementation."""
import argparse
import ctypes
import itertools
from pathlib import Path

from experiments.io import read, sha, write
from experiments.native import I, P, L, build, typed
from .nezha_features import load
from .transfer import MODEL


def run():
    weights=read(MODEL)
    w=weights["coefficients"]+[weights["intercept"]]
    if weights["rank"]!=5 or len(w)!=17 or not all(type(z) is int and abs(z)<=4095 for z in w):
        raise ValueError("unsupported readout")
    forward=build("tracecheck").verify_transfer
    forward.argtypes=[I,I,I,P,P,P,P,P]
    forward.restype=L
    records=read("v2/results/nezha-later.json")["cases"]
    checks=[]
    for case,r in zip(load("later"),records,strict=True):
        if case["id"]!=r["id"]:
            raise ValueError("case order")
        m=r["models"]["adapted"]
        n=len(case["rows"])
        c=len(case["services"])
        if not 0<=n<=4096 or not 2<=c<=64:
            raise ValueError("episode size")
        entries=[]
        for j,values in enumerate(case["rows"]):
            seen=set()
            for col in values:
                if len(col)!=15 or type(col[0]) is not int or not 0<=col[0]<c or col[0] in seen:
                    raise ValueError("invalid column")
                entries.extend((j,*col))
                seen.add(col[0])
        ranges=list(itertools.chain.from_iterable(case["floors"]))
        if len(ranges)!=c*14 or not all(type(x) is int and 0<=x<=4095 for x in entries+ranges):
            raise ValueError("profile range")
        if any(f[8]>1 or f[9]>1 or f[10]>1 or f[13]>1 for f in case["floors"]):
            raise ValueError("malformed calibration")
        output=(I*(2+c))()
        keep=typed(I,(int(i in m["keep"]) for i in range(n)))
        worlds=forward(n,c,len(entries)//16,typed(I,entries),typed(I,ranges),typed(I,w),keep,output)
        distance=1 if output[0] else 2 if output[1] else 3
        if (worlds!=1+n*(n+1)//2 or m["scores"]!=output[2:] or m["safe"]!=distance-1
                or m["status"]!=("stable" if distance==3 else "flip")):
            raise AssertionError((case["id"],worlds,list(output),m["safe"]))
        checks.append(dict(id=case["id"],worlds=worlds,one=output[0],two=output[1],
                           singles=n,pairs=n*(n-1)//2,values=worlds*c))
    if len(checks)!=49:
        raise ValueError("coverage")
    totals={field:sum(z[field] for z in checks) for field in ("worlds","singles","pairs","values")}
    return dict(**totals,mismatches=0,episodes=checks,model=sha(MODEL),source=sha("experiments/tracecheck.cpp"))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path(".work/tracecheck.json"))
    args=ap.parse_args()
    result=run()
    write(args.out,result)
    print({k:v for k,v in result.items() if k!="episodes"},flush=True)
