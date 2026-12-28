"""Discrete training with a measured, exact count of verification states.

Each coordinate move is scored by the same deletion semantics as deployment.
A matched run with the state price set to zero isolates the effect of that price.
"""
import argparse
import ctypes as ct
import gzip
import json
from itertools import chain,product
from pathlib import Path
import random

from experiments.io import read,write,sha
from experiments.native import typed,I,P,build
from manyworlds.model import canonical,require,digest
from manyworlds.v3 import Model,spectrum
from paired.trial import configurations
from round3.retention import predict
from .inputs import preparation,WEIGHTS,PRIOR

# Three thresholds on the duration bin. Independent plateaus permit a high
# duration to be discounted during the search. The eight-bit feature suffix
# includes the largest peer duration, both alarm bands and the gateway error.
AXES=[
    (6,7,8,9,10,11,12,13,14,15,16),
    (10,11,12,13,14,15,16,17,18,19,20,21),
    (14,15,16,17,18,19,20,21,22,23),
    (0,1,2,3,4,6,8,10,12),
    (2,4,6,8,10,12,14,16),
    (4,6,8,10,12,14,16),
    (6,8,9,10,11,12,14,16,18),
    (6,8,9,10,11,12,14,16,18),
    (0,2,4,6,8,12),
    (0,2,4,6,8,12),
    (0,2,4,6,8)
]
STARTS=[(8,13,17,2,8,10,10,10,0,0,0),
        (11,14,19,4,8,8,9,10,4,2,0),
        (12,16,20,8,8,8,10,12,0,0,2)]
PRICES={"accuracy":0,"state":9}
SEEDS=(1291,917,3183)
INPUTS=tuple(product(range(24),range(8),range(2),range(3),range(2),range(2)))


def table(theta):
    a,b,c,l,u,v,warn,fail,discount,collision,edge=theta
    out=[0]
    for lat,peer,err,level,alarm,gate in INPUTS:
        timing=0 if lat<a else l if lat<b else u if lat<c else v
        tagged=fail if err or level==2 else warn if level==1 else 0
        value=max(timing,tagged)
        if not tagged:
            value-=discount*alarm+collision*int(3*peer>=lat)
        elif err and gate:
            value+=edge
        out.append(max(0,value))
    return out


class Costs:
    def __init__(self,rows):
        self.m=build("trainwork").work_train
        self.m.argtypes=[P,P,I,P]
        self.m.restype=I
        self.features=typed(I,chain.from_iterable(row for case,y,*_ in rows for row in case))
        self.buffer=(I*(5*len(rows)))()
        self.y=[y for x,y,*z in rows]

    def run(self,values):
        require(len(values)==4609,"table")
        n=len(self.y)
        require(self.m(self.features,typed(I,values),n,self.buffer)==n,"training kernel")
        return self.buffer[:]

    def evaluate(self,values):
        r=self.run(values)
        correct=stable=fail=unsupported=0
        for i,y in enumerate(self.y):
            right=r[5*i]==y
            correct+=right
            stable+=r[5*i+1]*right
            fail+=r[5*i+1]*(not right)
            unsupported+=r[5*i]<0
        return dict(correct=correct,stable_correct=stable,stable_wrong=fail,unsupported=unsupported,
                    active=sum(r[4::5]),states=sum(r[2::5]),scores=sum(r[3::5]),n=len(self.y))


def validate(model,rows):
    costs=Costs(rows)
    out=costs.run(model.votes)
    for i,(matrix,y,*_) in enumerate(rows):
        z=[model.route(cells) for cells in matrix]
        work=spectrum(model,z)["work"]
        result=predict(model,z)
        expected=[-1 if result["label"] is None else model.services.index(result["label"]),
                  int(result["stable"]),work["pool_states"],work["service_scores"],len(z)-z.count(None)]
        require(out[5*i:5*i+5]==expected,"training and deployment disagree")
    return costs.evaluate(model.votes)


def objective(d,price):
    # Common integer scale. At the nonzero price, 1,112 saved states are
    # worth roughly one correct call. Both arms charge for stable mistakes.
    return (10000*d["correct"]+600*d["stable_correct"]-3200*d["stable_wrong"]
            -3200*d["unsupported"]-price*(d["states"]+d["scores"]))


def train(costs,initial,seed,price,cache):
    def get(point):
        if point not in cache:
            cache[point]=costs.evaluate(table(point))
        return objective(cache[point],price)
    theta=initial
    trace=[]
    order=list(range(len(theta)))
    rng=random.Random(seed)
    for round_number in range(4):
        rng.shuffle(order)
        changes=0
        for j in order:
            best=theta
            for value in AXES[j]:
                x=theta[:j]+(value,)+theta[j+1:]
                if x[0]<x[1]<x[2] and get(x)>get(best):
                    best=x
            if best!=theta:
                changes+=1
                theta=best
        trace.append(dict(epoch=round_number+1,coefficients=theta,utility=get(theta),changes=changes))
        if not changes:
            break
    return theta,trace


def spec(theta,price,seed,signature):
    base=read(PRIOR)
    training=dict(method="direct state counting",coefficients=theta,price=price,seed=seed,data=signature,
                  code=sha(__file__),evaluator=sha("experiments/trainwork.cpp"))
    return dict(base,training=training,votes=table(theta))


def fit(dest):
    require(not any(dest.glob("*.json*")),"use an empty output directory")
    x=preparation()
    signature=digest(x)
    fit=Costs(x["fit"])
    dev=Costs(x["dev"])
    cache={}
    bank={}
    chosen={}
    for method,price in PRICES.items():
        for j,(start,seed) in enumerate(zip(STARTS,SEEDS,strict=True)):
            key=f"{method}-{j}"
            theta,trace=train(fit,start,seed,price,cache)
            weights=spec(theta,price,seed,signature)
            training=cache[theta]
            stats=dev.evaluate(weights["votes"])
            bank[key]=dict(weights=weights,fit=training,development=stats,trace=trace)
            print(key,theta,training,stats,flush=True)
        chosen[method]=max([k for k in bank if k.startswith(method+"-")],
                           key=lambda k:objective(bank[k]["development"],price))
    for key in chosen.values():
        item=bank[key]
        model=Model.from_dict(json.loads(canonical(item["weights"])))
        for source,metric in (("fit","fit"),("dev","development")):
            require(validate(model,x[source])==item[metric],"objective accounting")
    report=dict(selected=chosen,points=len(cache),data=signature,prices=PRICES,
                timing_rule=dev.evaluate(configurations()["clock-rule"].votes),
                paired=dev.evaluate(Model.read(PRIOR).votes))
    dest.mkdir(parents=True,exist_ok=True)
    write(dest/"search.json",bank)
    write(dest/"selection.json",report)
    for method,k in chosen.items():
        write(dest/(method+".json"),bank[k]["weights"])
    print(report,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=WEIGHTS)
    a=p.parse_args()
    fit(a.out)
