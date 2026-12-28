"""Paired worlds and independent owner-conditional counts check the reverse sweep."""
from itertools import combinations
import random
import unittest
from manyworlds.v3 import Model,pivotal,label
from manyworlds.v3.reverse import reverse_pivotal


class Adjoint(unittest.TestCase):
    def test_ties_saturation_and_zero_rows(self):
        rng=random.Random(816221)
        for n in (0,1,2,4,7,10,11,18,24,48):
            for rep in range(12):
                m=Model(tuple(range(rng.randint(2,6))),rng.randrange(2,7),{},(),"")
                rows=[(rng.choice(m.services),rng.randrange(3),rng.randint(1,5)) if rng.random()<0.85 else None
                      for i in range(n)]
                answer=reverse_pivotal(m,rows)
                self.assertEqual(answer,pivotal(m,rows))
                if n<=10:
                    labels={}
                    counts=[[0]*n for i in rows]
                    for d in range(n+1):
                        for cut in combinations(range(n),d):
                            z=label(m.scores([v for j,v in enumerate(rows) if j not in cut]))
                            labels[cut]=z
                            for i in cut:
                                old=labels[tuple(k for k in cut if k!=i)]
                                counts[i][d-1]+=old!=z
                    self.assertEqual(answer,counts)
        m=Model(("a","b"),5,{},(),"")
        rows=[(0,0,5)]*10+[(1,1,4)]*15+[(0,2,6)]*8+[None]*6
        self.assertEqual(reverse_pivotal(m,rows),pivotal(m,rows))
