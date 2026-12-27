"""Fit Collector latency thresholds to minimum witnesses in training data."""
import argparse
from itertools import combinations
from pathlib import Path

import numpy as np

from experiments.capture import SERVICES
from experiments.derive import config
from experiments.io import labels, stream, write
from experiments.native import masks
from manyworlds.model import features, parse, winner, wire_size
from manyworlds.v2.model import Model
from .native import Kernel


def data(model):
    kernel=Kernel()
    counts=[0,0,0]
    times,errors,critical,sizes=[],[],[],[]
    for folder in ("data","v2/data"):
        truth=labels(folder,"train")
        for key,obs in stream(folder,"train"):
            if key=="reference":
                continue
            parsed=[parse(o) for o in obs]
            codes=[features(x,SERVICES,model.cuts) for x in parsed]
            rows=[tuple(x for i in row for x in model.table[i]) for row in codes]
            z=kernel.worlds(model,rows)
            c=len(SERVICES)
            target=SERVICES.index(truth[key]["service"])
            indices=set()
            depth=0
            if winner(z[:c])==target:
                for j,cut in enumerate(masks(len(rows))):
                    if depth and len(cut)>depth:
                        break
                    if winner(z[j*c:j*c+c])!=target:
                        depth=len(cut)
                        indices.update(cut)
            counts[depth]+=1
            for i,(_,spans,_) in enumerate(parsed):
                times.append([max((ns for name,ns,_ in spans if name==s),default=0) for s in SERVICES])
                errors.append(any(failed for _,_,failed in spans))
                critical.append(i in indices)
                sizes.append(wire_size(obs[i]))
            if sum(counts)%120==0:
                print("training windows",sum(counts),"witness traces",sum(critical),flush=True)
    return counts,np.asarray(times),np.asarray(errors),np.asarray(critical),np.asarray(sizes)


def bits(values):
    return int.from_bytes(np.packbits(values,bitorder="little").tobytes(),"little")


def search(model,times,errors,critical,sizes):
    # A mask per bit of the byte price gives an exact sum in a few popcounts.
    planes=[bits((sizes>>k)&1) for k in range(int(sizes.max()).bit_length())]
    required,targets=bits(errors),bits(critical)
    total=int(sizes.sum())
    options=[round(2**(j/8),9) for j in range(-24,17)]
    cuts=[[round(model.cuts[s][-1]*z) for z in options]+[2**63-1] for s in SERVICES]
    pools=[[bits(times[:,j]>=t) for t in ts] for j,ts in enumerate(cuts)]

    def stats(mask):
        count=mask.bit_count()
        size=sum((mask & plane).bit_count()<<k for k,plane in enumerate(planes))
        hit=(mask & targets).bit_count()
        return dict(traces=count,bytes=size,critical=hit,F2=5*hit/(4*targets.bit_count()+count))

    def value(item):
        return item["critical"],item["F2"],-item["bytes"]

    def union(which,free=()):
        mask=required
        for j,k in enumerate(which):
            if j not in free:
                mask|=pools[j][k]
        return mask

    choices=range(len(cuts[0]))
    curve=[stats(union([k]*len(SERVICES))) for k in choices]
    start=max((k for k in choices if 5*curve[k]["bytes"]<=total),key=lambda k:value(curve[k]))
    current=[start]*len(SERVICES)
    best=curve[start]
    # Change two service thresholds at once so one can give up space for
    # another. No claim of global optimality for this static approximation.
    history=[best]
    for _ in range(4):
        before=current.copy()
        for a,b in combinations(range(len(SERVICES)),2):
            shared=union(current,(a,b))
            for i in choices:
                first=shared|pools[a][i]
                for j in choices:
                    mask=first|pools[b][j]
                    if (mask & targets).bit_count()<best["critical"]:
                        continue
                    item=stats(mask)
                    if 5*item["bytes"]<=total and value(item)>value(best):
                        current[a],current[b]=i,j
                        best=item
        if current==before:
            break
        history.append(best)
    selected={s:cuts[j][current[j]] for j,s in enumerate(SERVICES)}
    if stats(union(current))!=best:
        raise AssertionError("threshold accounting")
    return selected,dict(critical_traces=targets.bit_count(),bytes=total,selected=best,
                         errors_only=stats(required),uniform=curve[start],improvements=history)


def derive(weights,out):
    m=Model.read(weights)
    if tuple(SERVICES)!=m.services:
        raise ValueError("unexpected service list")
    counts,*arrays=data(m)
    thresholds,report=search(m,*arrays)
    report.update(min_one=counts[1],min_two=counts[2],windows=sum(counts))
    policy=dict(model=m.fingerprint,retain_errors=True,latency_ns=thresholds,training=report)
    if any((out/name).exists() for name in ("rule.json","collector.yaml")):
        raise FileExistsError("use a fresh rule directory")
    write(out/"rule.json",policy)
    (out/"collector.yaml").write_text(config(policy))
    print(policy,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--weights",type=Path,default=Path("v2/weights/joint.json"))
    ap.add_argument("--out",type=Path,default=Path("v2/otel"))
    args=ap.parse_args()
    derive(args.weights,args.out)
