"""Check exact operation charging and budget-two labels during fitting."""
import random
import unittest

from economy.learn import Costs,table,STARTS,validate
from economy.trial import specs
from manyworlds.v3 import Model


class Training(unittest.TestCase):
    def test_reachable_work(self):
        rng=random.Random(12751)
        rows=[]
        for i in range(75):
            n=rng.randint(3,45)
            choices=[rng.randrange(4609) for j in range(n)]
            x=[[0 if rng.random()>.45 else rng.choice(choices) for j in range(6)] for k in range(48)]
            rows.append((x,i%6))
        rows.append(([[0]*6]*48,0))
        rows.append(([[4200,0,0,0,0,0]]*48,1))
        for k,s in specs().items():
            candidate=Model.from_dict(s)
            self.assertEqual(validate(candidate,rows),Costs(rows).evaluate(s["votes"]))
        for theta in STARTS:
            values=table(theta)
            self.assertEqual(len(values),4609)
            self.assertEqual(values[0],0)
            self.assertGreaterEqual(min(values),0)
            self.assertLess(max(values),64)


if __name__=="__main__":
    unittest.main()
