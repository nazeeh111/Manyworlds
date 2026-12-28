"""Small reference universes for the all-order counter and archive."""
from itertools import combinations
from math import comb
import random
import unittest
from types import SimpleNamespace

import check_v3
from manyworlds.v3.archive import choose
from manyworlds.v3.audit import paths
from manyworlds.v3.count import spectrum,condition,pivotal,integrated
from manyworlds.v3.model import label,scores


def subsets(n):
    for k in range(n+1):
        yield from combinations(range(n),k)


class Orders(unittest.TestCase):
    def test_all_worlds(self):
        rng=random.Random(602)
        for _ in range(110):
            c=rng.randint(2,5)
            n=rng.randint(0,9)
            rank=rng.randint(2,6)
            model=SimpleNamespace(rank=rank,services=list(range(c)))
            m=vars(model)
            rows=[(rng.randrange(c),rng.randrange(3),rng.randint(1,5)) if rng.random()<0.8 else None for i in range(n)]
            counts=[[0]*(n+1) for j in range(c+1)]
            impact=[[0]*n for i in range(n)]
            winners={}
            for d in subsets(n):
                v=check_v3.evaluate(m,[r for i,r in enumerate(rows) if i not in d])
                w=winners[d]=label(v)
                counts[-1 if w is None else w][len(d)]+=1
                for j in d:
                    if winners[tuple(t for t in d if t!=j)]!=w:
                        impact[j][len(d)-1]+=1
            self.assertEqual(spectrum(model,rows)["counts"],counts)
            self.assertEqual(check_v3.mass(m,rows)[0],counts)
            self.assertEqual(pivotal(model,rows),impact)
            for votes in impact:
                self.assertTrue(0<=integrated(votes)<=1)
            base,targets=paths(model,rows)
            self.assertEqual(base,check_v3.evaluate(m,rows))
            for c in list(range(c))+[None]:
                dist=check_v3.first(counts[-1 if c is None else c])
                if dist is None:
                    self.assertNotIn(c,targets)
                else:
                    self.assertEqual(len(targets[c]),dist)
                    self.assertEqual(winners[tuple(targets[c])],c)

    def test_shared_and_private(self):
        rng=random.Random(195)
        for _ in range(65):
            c,n,rank=4,rng.randrange(9),rng.randint(2,6)
            rows=[[(s,rng.randrange(3),rng.randint(1,8)) for s in range(c) if rng.random()<0.32] for i in range(n)]
            expected=[[0]*(n+1) for j in range(c+1)]
            for d in subsets(n):
                v=scores([t for i,r in enumerate(rows) if i not in d for t in r],c,rank)
                w=label(v)
                expected[-1 if w is None else w][len(d)]+=1
            self.assertEqual(condition(rows,c,rank)["counts"],expected)
        self.assertEqual(condition([[(0,0,2),(1,0,3)]]*4,2,3,limit=15)["status"],"unresolved")

    def test_allocation(self):
        rng=random.Random(336)
        for _ in range(80):
            n=rng.randint(1,10)
            cost=[rng.randint(1,18) for _ in range(n)]
            impact=[rng.randint(0,10) for _ in range(n)]
            cap=rng.randint(0,sum(cost))
            kept,optimal,_=choose(cost,impact,cap)
            metric=lambda a:(sum(impact[j] for j in a),len(a),-sum(cost[j] for j in a))
            self.assertTrue(optimal)
            self.assertEqual(metric(kept),max(metric(s) for s in subsets(n) if -metric(s)[2]<=cap))
        self.assertEqual(choose([2],[7],3,0),([],False,0))

    def test_big_integers_and_limits(self):
        model=SimpleNamespace(rank=5,services=["a","b"])
        rows=[(0,0,7)]*96
        hist=spectrum(model,rows)["counts"]
        self.assertEqual(hist[0][48],comb(96,48))
        self.assertEqual(hist[-1][-1],1)
        with self.assertRaisesRegex(ValueError,"unresolved"):
            check_v3.mass(vars(model),rows)
