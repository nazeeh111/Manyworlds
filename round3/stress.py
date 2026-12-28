"""Exhaustive reference for small and boundary-sized synthetic windows."""
import argparse
from collections import Counter
from pathlib import Path
import random

from experiments.io import write
from experiments.native import masks
from manyworlds.v3 import Model,label
from manyworlds.v3.audit import nearest
from manyworlds.model import require
from .native import Batch
from .timing import Clock
from .calibrate import WEIGHTS


def run(n):
    rng=random.Random(77191)
    model=Model.read(WEIGHTS)
    batch=Batch(model)
    clock=Clock(batch)
    counters=Counter()
    for i in range(n):
        m=(0,1,2,3,5,6,7,12,16,32,48,63,64)[i%13]
        c=rng.choice((1,2,6))
        high=rng.choice((1,3,63))
        rows=[(rng.randrange(c),rng.randrange(3),rng.randint(1,high)) if rng.random()<0.85 else None for _ in range(m)]
        base,w,t,cut=nearest(model,rows)
        depth=min(3,len(cut)) if w is not None else 3
        matrix=batch.worlds(rows)
        expected=3
        for j,d in enumerate(masks(m)):
            z=matrix[6*j:6*j+6]
            if m<=12 or j%137==0:
                require(z==model.scores([row for i,row in enumerate(rows) if i not in d]),"reference scores")
                counters["scores"]+=6
            if label(z)!=w:
                expected=min(expected,len(d))
        require(depth==expected,"minimum depth")
        clock.compare(rows,depth,i,1)
        counters[f"depth{depth}"]+=1
        counters["states"]+=len(matrix)//6
    return dict(cases=n,**counters)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path(".work/stress3.json"))
    p.add_argument("--cases",type=int,default=1500)
    a=p.parse_args()
    r=run(a.cases)
    write(a.out,r)
    print(r)
