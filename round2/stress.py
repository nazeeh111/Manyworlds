"""Native and portable implementations versus explicit subset scoring."""
import argparse
import random

from experiments.io import write
from experiments.native import masks
from manyworlds.model import winner
from manyworlds.v2.audit import solve
from manyworlds.v2.model import Model
from .native import Kernel, MODES


def run(count):
    kernel=Kernel()
    rng=random.Random(331204)
    outcomes=[0]*4
    worlds=0
    for rep in range(count):
        n=rng.choice([0,1,2,3,4,5,8,12,20,48,64]) if rep<150 else rng.randrange(17)
        c,h,r=rng.randint(2,7),rng.choice([1,3,3]),rng.choice([1,2,3,5,7,18,64])
        model=Model(tuple(map(str,range(c))),r,h,{},(),"fixture")
        rows=[]
        for _ in range(n):
            row=[0]*(c*h)
            for j in range(c):
                row[j*h+rng.randrange(h)]=rng.choice([0,0,0,1,2,4,4,4095])
            rows.append(tuple(row))
        fast=kernel.worlds(model,rows)
        base=winner(fast[:c])
        depth=3
        for j,d in enumerate(masks(n)):
            result=list(model.scores([row for k,row in enumerate(rows) if k not in d]))
            if result!=fast[j*c:j*c+c]:
                raise AssertionError((rep,d,result,fast[j*c:j*c+c]))
            if winner(result)!=base:
                depth=min(depth,len(d))
            worlds+=1
        outcomes[depth]+=1
        answer=solve(model,rows)
        if answer["certified_through"]!=depth-1:
            raise AssertionError((rep,depth,answer))
        kernel.time(model,rows,depth,1,1)
        if (rep+1)%250==0:
            print("checked",rep+1,worlds,flush=True)
    return dict(cases=count,worlds=worlds,minimum_one=outcomes[1],minimum_two=outcomes[2],
                stable=outcomes[3],methods=MODES,mismatches=0,seed=331204)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--count",type=int,default=2500)
    ap.add_argument("--out",default=".work/v2-stress.json")
    args=ap.parse_args()
    result=run(args.count)
    write(args.out,result)
    print(result)
