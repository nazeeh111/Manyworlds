"""Stress the extremal laws with direct masks and adversarial certificates."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import random
import unittest

import check_dependence
from experiments.io import read
from manyworlds.model import digest
from manyworlds.v3 import Model,label
from manyworlds.v3.dependence import Pricing,bounds


class Extremes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=read("v3/paired/weights/deployed.json")
        cls.model=Model.from_dict(cls.spec)
        cls.x=read("v3/paired/example/incident.json")
        cls.cert=read("v3/paired/example/dependence.json")
        cls.p=Fraction(19,100)

    def test_small_complete_duals(self):
        rng=random.Random(739735)
        m=self.model
        for i in range(90):
            n=1+i%9
            p=(Fraction(1,4),Fraction(1,2),Fraction(6,7))[i%3]
            rows=[None if rng.random()<.18 else (rng.randrange(3),rng.randrange(2),rng.randrange(1,5)) for j in range(n)]
            if not any(rows):
                rows[0]=(1,0,2)
            pr=Pricing(m,rows)
            prices=[rng.randint(-10,10) for _ in pr.types]
            prices[-1]=0
            proposal=pr.optimal(prices)
            cert=bounds(m,rows,"x",p)
            self.assertEqual(cert["status"],"complete")
            check_dependence.check_rows(self.spec,rows,"x",cert,p)
            brute={}
            ref=label(m.scores(rows))
            for mask in product([False,True],repeat=n):
                alive=[r for r,z in zip(rows,mask) if not z]
                k=sum(mask)
                flip=int(label(m.scores(alive))!=ref)
                parts=[sum(z and r==a for z,r in zip(mask,rows)) for a in pr.types]
                cost=sum(c*v for c,v in zip(prices,parts))
                if (k,flip) not in brute or cost<brute[k,flip]:
                    brute[k,flip]=cost
                for side,sign in (("lower",-1),("upper",1)):
                    q=cert[side]
                    self.assertGreaterEqual(q["by_size"][k]+sum(a*b for a,b in zip(q["prices"],parts)),
                                            q["scale"]*flip*sign)
            self.assertEqual(brute,{k:v[0] for k,v in proposal.items()})

    def test_fixed_laws_and_limits(self):
        for n in [1,4,8,48]:
            r=[(0,1,17)]*n
            q=bounds(self.model,r,"x",self.p)
            self.assertEqual(q["lower"]["rate"],str(self.p**n))
            self.assertEqual(q["upper"]["rate"],str(self.p**n))
        for rows in ([],[None]*48,[(1,2,5)]*49):
            self.assertEqual("unresolved",bounds(self.model,rows,"x")["status"])
        self.assertEqual("unresolved",bounds(self.model,self.model.encode(self.x)[1],"x",limit=0)["status"])
        for p in (Fraction(0),Fraction(2),Fraction(1,1000001)):
            with self.assertRaises(ValueError):
                bounds(self.model,[(0,0,1)],"x",p)

    def test_independent_checker_tamper(self):
        test=check_dependence.verify
        self.assertTrue(test(self.spec,self.x,self.cert,self.p)["valid"])
        for key in ("atoms","rate","prices","by_size","negative","denominator","scale","extra"):
            bad=deepcopy(self.cert)
            q=bad["upper"]
            if key=="atoms":
                q[key][0][1]+=1
            elif key=="rate":
                q[key]="1"
            elif key in ("prices","by_size"):
                q[key][0]-=1
            elif key=="negative":
                q["atoms"][0][0][0]=-1
            elif key=="extra":
                q["unknown"]=1
            else:
                q[key]+=1
            with self.assertRaises(ValueError,msg=key):
                test(self.spec,self.x,bad,self.p)
        with self.assertRaises(ValueError):
            test(self.spec,self.x,self.cert,Fraction(1,3))
        with self.assertRaises(ValueError):
            test(self.spec,self.x[::-1],self.cert,self.p)
        with self.assertRaisesRegex(ValueError,"limit"):
            test(self.spec,self.x,self.cert,self.p,0)
        rebuilt=bounds(self.model,self.model.encode(self.x)[1],digest(self.x))
        self.assertEqual(rebuilt,self.cert)

    def test_nontight_dual_in_unseen_column(self):
        # One active observation and two inert ones admit six type patterns.
        # Force the checker to exercise the global inequality independently
        # of the simplex by testing every exact local cost directly.
        rows=[(0,1,2),None,None]
        table,work=check_dependence.price_test(self.spec,rows,{rows[0]:-7,None:3},32)
        self.assertEqual(table,{(0,0):0,(1,0):3,(2,0):6,(1,1):-7,(2,1):-4,(3,1):-1})
        self.assertEqual(work,2)


if __name__=="__main__":
    unittest.main()
