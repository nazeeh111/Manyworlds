"""Compare the cause diagram to direct truth tables, including skipped variables."""
from fractions import Fraction
from math import prod
import random
import unittest

from manyworlds.model import Invalid
from manyworlds.v3 import Model,label
from manyworlds.v3.outages import diagram,distribution,probabilities,group_paths


class Causes(unittest.TestCase):
    def test_random(self):
        rng=random.Random(9013)
        for _ in range(160):
            n,m=rng.randrange(12),rng.randrange(8)
            model=Model(("a","b","c"),rng.randint(2,5),{},(),"")
            rows=[(rng.randrange(3),rng.randrange(3),rng.randint(1,7)) if rng.randrange(4) else None for j in range(n)]
            g={f"cause {i}":[j for j in range(n) if rng.random()<0.27] for i in range(m)}
            rates={k:Fraction(rng.randrange(9),8) for k in g}
            expected=[[0]*(m+1) for i in range(4)]
            risk=[Fraction() for i in range(4)]
            for mask in range(1<<m):
                event={k for j,k in enumerate(g) if mask>>j&1}
                gone={j for k in event for j in g[k]}
                z=label(model.scores([r for j,r in enumerate(rows) if j not in gone]))
                w=3 if z is None else z
                expected[w][len(event)]+=1
                risk[w]+=prod(p if k in event else 1-p for k,p in rates.items())
            graph=diagram(model,rows,g)
            self.assertEqual(distribution(graph),expected)
            self.assertEqual(probabilities(graph,rates),risk)
            for i,path in enumerate(group_paths(graph)):
                self.assertEqual(len(path) if path is not None else None,
                                 next((j for j,x in enumerate(expected[i]) if x),None))
                if path is not None:
                    lost={j for k in path for j in g[k]}
                    w=label(model.scores([r for j,r in enumerate(rows) if j not in lost]))
                    self.assertEqual(w,None if i==3 else i)

    def test_invalid(self):
        model=Model(("a","b"),2,{},(),"")
        rows=[(0,0,4),(1,0,2)]
        for g in ({"bad":[-1]},{"bad":[2]},{"bad":[False]},{"bad":[1,1]}):
            with self.assertRaises(Invalid):
                diagram(model,rows,g)
        graph=diagram(model,rows,{"x":[0],"y":[0,1]},limit=1)
        self.assertEqual(graph["status"],"unresolved")
        with self.assertRaises(Invalid):
            distribution(graph)
