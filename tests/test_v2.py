"""Property checks against finite enumeration, including ties and no votes."""
import itertools
import random
import unittest

from manyworlds.model import winner
from manyworlds.v2.archive import Problem, capped, optimize
from manyworlds.v2.audit import floors, solve
from manyworlds.v2.model import Model


def sample(rng,n):
    c=rng.randrange(2,5)
    width=rng.choice([1,3,3])
    model=Model(tuple(map(str,range(c))),rng.randint(1,6),width,{},(),"test")
    rows=[]
    for i in range(n):
        row=[0]*(width*c)
        for j in range(c):
            row[j*width+rng.randrange(width)]=rng.choice([0,0,1,2,3,5])
        rows.append(tuple(row))
    return model,rows


def exact(model,rows):
    # Each index denotes precisely the set of traces still present.
    result={}
    for mask in range(1<<len(rows)):
        scores=[]
        for c in range(len(model.services)):
            heads=[]
            for h in range(model.width):
                votes=[r[c*model.width+h] for i,r in enumerate(rows) if (mask>>i)&1]
                heads.append(sum(sorted(votes,reverse=True)[:model.rank]))
            scores.append(max(heads))
        result[mask]=scores
    return result


def bad_restorations(scores,n,budget):
    full=(1<<n)-1
    # Mark every intermediate restored input that fails at least one world.
    bad=set()
    for d in range(1<<n):
        if d.bit_count()>budget:
            continue
        values=scores[full^d]
        w=winner(values)
        for restored in range(1<<n):
            replay=scores[restored & ~d]
            if winner(replay)!=w or (values[w] and not replay[w]):
                bad.add(restored)
    return bad


class V2Properties(unittest.TestCase):
    def test_depth_and_floor(self):
        rng=random.Random(971)
        for _ in range(140):
            n=rng.randrange(9)
            model,rows=sample(rng,n)
            full=(1<<n)-1
            scores=exact(model,rows)
            w=winner(scores[full])
            distance=min(((full^z).bit_count() for z,v in scores.items() if winner(v)!=w),default=float("inf"))
            for value,gone in floors(rows,model.width*w,model.width,model.rank,n):
                self.assertEqual(value,min(v[w] for z,v in scores.items() if (full^z).bit_count()==len(gone)))
            for k in [0,1,2,4,n+1]:
                out=solve(model,rows,k)
                self.assertEqual(out["winner"],w)
                self.assertEqual(out["certified_through"],min(distance-1,k))
                if distance<=k:
                    self.assertEqual(out["status"],"flip")
                    self.assertEqual(len(out["removed"]),distance)
                    self.assertNotEqual(winner(scores[full^sum(1<<i for i in out["removed"])]),w)
                else:
                    self.assertEqual(out["status"],"stable")
                limited=solve(model,rows,k,0)
                self.assertLess(limited["certified_through"],distance)
                if limited["status"]!="unresolved":
                    self.assertEqual(out["status"],limited["status"])

    def test_minimum_bytes_against_all_partial_restorations(self):
        rng=random.Random(5909)
        for _ in range(65):
            n=rng.randrange(8)
            model,rows=sample(rng,n)
            scores=exact(model,rows)
            sizes=[rng.randint(1,20) for _ in rows]
            for k in [0,1,2]:
                bad=bad_restorations(scores,n,k)
                def feasible(mask):
                    return not any(r & mask==mask for r in bad)
                costs=[]
                problem=Problem(model,rows,sizes,k)
                problem.constraints(100000)
                for a in scores:
                    ok=feasible(a)
                    self.assertEqual(ok,problem.violation(a) is None)
                    if ok:
                        costs.append(sum(s for i,s in enumerate(sizes) if a & 1<<i))
                keep,detail=optimize(model,rows,sizes,k)
                self.assertTrue(detail["optimal"])
                self.assertTrue(feasible(sum(1<<i for i in keep)))
                self.assertEqual(sum(sizes[i] for i in keep),min(costs))
                for limits in [(0,100000),(1000,0)]:
                    keep,_=optimize(model,rows,sizes,k,*limits)
                    self.assertTrue(feasible(sum(1<<i for i in keep)))
                keep,detail=capped(model,rows,sizes,min(costs),k)
                self.assertEqual(detail["certified_through"],k)
                self.assertLessEqual(sum(sizes[i] for i in keep),min(costs))

    def test_bound_can_be_inconclusive(self):
        # Both classes lose together. Spending no fallback work must not
        # establish stability or report an unverified change.
        m=Model(("a","b"),2,1,{},(),"test")
        rows=[(5,4),(5,4),(1,0)]
        self.assertEqual(solve(m,rows,2,0)["status"],"unresolved")
        result=solve(m,rows,2)
        self.assertEqual(result["status"],"stable")
        self.assertGreater(result["work"]["rejoins"],0)

    def test_partial_restore_counterexample(self):
        # Keeping the first trace reproduces the full answer. Restoring
        # only the rival flips it. A genuine archive must also keep support.
        m=Model(("a","b"),2,1,{},(),"test")
        rows=[(4,0),(0,7),(4,0)]
        self.assertEqual(winner(m.scores(rows[:1])),winner(m.scores(rows)))
        self.assertEqual(winner(m.scores(rows[:2])),1)
        self.assertEqual(optimize(m,rows,[1,2,1],0)[0],[0,2])


if __name__=="__main__":
    unittest.main()
