"""Property tests with deliberately frequent ties, overlaps and large budgets."""
import argparse
from collections import Counter
from pathlib import Path
import random
from .native import Kernel
from .io import write
from manyworlds.audit import solve
from tests.test_core import compare


def run(total):
    rng=random.Random(2231)
    stats=Counter()
    kernel=Kernel()
    for i in range(total):
        n=rng.randrange(9)
        c=rng.randrange(2,7)
        r=rng.randrange(1,7)
        budget=rng.randrange(n+3)
        v=[[rng.randrange(6) for j in range(c)] for _ in range(n)]
        answer=compare(v,r,c,budget)
        stats[answer["status"]]+=1
        stats["hard"]+=bool(answer["work"]["dp_rivals"])
        stats["merged"]+=answer["work"]["merges"]
        pair=solve(v,r,c,2)
        kernel.time(v,c,r,len(pair["removed"]) or 3,reps=1,rounds=1)
        stats["native"]+=1
        if i%1000==0:
            print(i,stats,flush=True)
    return dict(cases=total,seed=2231,**stats)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--n",type=int,default=10000)
    ap.add_argument("--out",type=Path,default=Path("results/stress.json"))
    ns=ap.parse_args()
    write(ns.out,run(ns.n))
