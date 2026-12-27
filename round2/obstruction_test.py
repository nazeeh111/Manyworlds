"""Brute-force native proof checks on tiny inputs, separate from the CPU study."""
from collections import Counter
import random

from check_archive import minimum_cost
from manyworlds.model import winner
from manyworlds.v2.archive import optimize
from manyworlds.v2.model import Model
from tests.test_v2 import sample, exact, bad_restorations
from .obstructions import Search


def test():
    engine=Search()
    rng=random.Random(5461)
    counts=Counter()
    for t in range(240):
        n=rng.randrange(8)
        model,rows=sample(rng,n)
        prices=[rng.randint(1,12) for _ in rows]
        lookup={1<<k:s for k,s in enumerate(prices)}
        full=(1<<n)-1
        scores=exact(model,rows)
        for budget in range(3):
            bad=bad_restorations(scores,n,budget)
            report=engine.generate(model,rows,prices,budget)
            if not report:
                raise AssertionError("tiny example unresolved")
            archive=sum(1<<i for i in report["kept"])
            if any((a & archive)==archive for a in bad):
                raise AssertionError("unsafe candidate")
            price=sum(prices[i] for i in report["kept"])
            for gone,missing in report["obstructions"]:
                before=scores[full^gone]
                after=scores[full^(gone|missing)]
                w=winner(before)
                if (gone & missing or gone.bit_count()>budget or
                        (winner(after)==w and (not before[w] or after[w]))):
                    raise AssertionError("invalid counterexample")
            proven=minimum_cost([e for _,e in report["obstructions"]],lookup)
            other=optimize(model,rows,prices,budget)[0]
            if not price==report["bytes"]==proven==sum(prices[i] for i in other):
                raise AssertionError("wrong minimum")
            counts["cases"]+=1
            counts["counterexamples"]+=len(report["obstructions"])
    # Support on the most significant bit. Keep unsigned masks intact.
    model=Model(("a","b"),3,1,{},(),"fixture")
    values=[(0,0)]*61+[(0,2)]*3
    result=engine.generate(model,values,[2]*64,2)
    if not result or result["kept"]!=[61,62,63] or engine.generate(model,values,[2]*64,2,1) is not None:
        raise AssertionError("mask width or resource handling")
    print(dict(counts),"plus 64-bit and exhaustion cases",flush=True)


if __name__=="__main__":
    test()
