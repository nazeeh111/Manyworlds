import random
import unittest
from math import comb
from check_counts import cardinalities
from manyworlds.v3 import Model, spectrum
from manyworlds.v3.wide import histogram,channel


class Wide(unittest.TestCase):
    def test_three_ways(self):
        rng=random.Random(137)
        for n in (0,1,2,5,9,10,12,18,24,32,48):
            for rep in range(15):
                model=Model(tuple(range(rng.randint(2,7))),rng.randint(2,6),{},(),"")
                rows=[(rng.choice(model.services),rng.randrange(3),rng.randrange(1,7))
                      if rng.random()<0.8 else None for _ in range(n)]
                h=histogram(model,rows)
                self.assertEqual(h,spectrum(model,rows)["counts"])
                self.assertEqual(h,cardinalities(vars(model),rows)[0])

    def test_five_of_hundreds(self):
        h=channel([13]*480,5)
        for j in range(481):
            self.assertEqual(h[min(j,5)*13][j],comb(480,j))
        model=Model(("a","b"),5,{},(),"")
        rows=[(0,2,7)]*300+[(1,1,34)]+[None]*49
        h=histogram(model,rows)
        for k in range(351):
            self.assertEqual(h[1][k],sum(comb(300,j)*comb(49,k-j) for j in range(296,301) if j<=k))
