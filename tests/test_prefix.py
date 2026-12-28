import random
import unittest

from check_counts import cardinalities
from check_v3 import mass
from math import comb


class Prefix(unittest.TestCase):
    def test_equivalence(self):
        rng=random.Random(3441)
        for _ in range(250):
            m=dict(services=["a","b","c"],rank=rng.choice([2,3,4,5]))
            q=[(rng.randrange(3),rng.randrange(3),rng.randint(1,7)) if rng.randrange(3) else None
               for i in range(rng.randrange(15))]
            self.assertEqual(cardinalities(m,q)[0],mass(m,q)[0])

    def test_concentrated(self):
        m=dict(services=["x","y"],rank=5)
        rows=[(0,0,2)]*35+[(1,0,9)]+[None]*12
        with self.assertRaisesRegex(ValueError,"unresolved"):
            mass(m,rows)
        counts,_=cardinalities(m,rows)
        for k in range(49):
            self.assertEqual(counts[1][k],sum(comb(35,j)*comb(12,k-j) for j in range(31,36) if k>=j))
        with self.assertRaisesRegex(ValueError,"unresolved"):
            cardinalities(m,rows,limit=20)
