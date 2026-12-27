"""No training dependencies. Reproducible random and exhaustive small oracles."""
import copy
import itertools
import random
import unittest
from pathlib import Path

import checker
from manyworlds import audit,pairs
from manyworlds.model import Invalid,Model,load_json,parse,scores,winner,wire_size
from manyworlds.retention import preserve,retain


def all_masks(n,k):
    for d in range(min(k,n)+1):
        yield from itertools.combinations(range(n),d)


def reference(v,r,c,drop):
    return [sum(sorted([row[j] for i,row in enumerate(v) if i not in drop],reverse=True)[:r]) for j in range(c)]


def compare(rows,r,c,b):
    n=len(rows)
    base=reference(rows,r,c,())
    w=base.index(max(base))
    plan=pairs.prepare(rows,r,c)
    masks=list(all_masks(n,b))
    values=[reference(rows,r,c,mask) for mask in masks]
    labels=[s.index(max(s)) for s in values]
    flip=next((d for d,y in zip(masks,labels) if y!=w),None)
    cert=audit.solve(rows,r,c,b)
    if cert["scores"]!=base or cert["winner"]!=w:
        raise AssertionError(cert)
    if flip is not None:
        if cert["status"]!="flip" or len(cert["removed"])!=len(flip) or cert["through"]!=len(flip)-1:
            raise AssertionError((rows,r,b,flip,cert))
        after=reference(rows,r,c,cert["removed"])
        if after.index(max(after))==w or cert["after"]!=after:
            raise AssertionError(cert)
    elif cert["status"]!="stable" or cert["through"]!=min(n,b):
        raise AssertionError((rows,r,b,cert))
    for j in range(c):
        if j==w:
            continue
        best=max(s[j]-s[w] for s in values)
        if checker.dual(rows,w,j,r,min(n,b))!=best:
            raise AssertionError(("dual",rows,r,b,j))
        for d,(bound,mask) in enumerate(pairs.margins(plan,w,j)[0][:b+1]):
            target=max(s[j]-s[w] for s,m in zip(values,masks) if len(m)==d)
            if bound!=target or pairs.world(plan,mask)[j]-pairs.world(plan,mask)[w]!=target:
                raise AssertionError(("groups",rows,r,b,j))
    keep,_,_=preserve(rows,r,c,b)
    keep_all,_,_=preserve(rows,r,c,b,True)
    for mask,s,l in zip(masks,values,labels):
        if len(mask)<=2 and pairs.world(plan,mask)!=s:
            raise AssertionError(("pair",rows,r,mask))
        if winner(reference(rows,r,c,set(mask)|set(range(n)).difference(keep)))!=l:
            raise AssertionError(("retention",rows,r,b,mask))
        if reference(rows,r,c,set(mask)|set(range(n)).difference(keep_all))!=s:
            raise AssertionError(("all scores",rows,r,b,mask))
    return cert


class Algorithms(unittest.TestCase):
    def test_general(self):
        rng=random.Random(937)
        for i in range(300):
            n,c=rng.randrange(9),rng.randrange(2,6)
            rows=[[rng.randrange(5) for _ in range(c)] for _ in range(n)]
            compare(rows,rng.randrange(1,6),c,rng.randrange(10))

    def test_tiny_exhaustive(self):
        for flat in itertools.product((0,1),repeat=6):
            v=[flat[i:i+2] for i in (0,2,4)]
            for r in (1,2,3):
                compare(v,r,2,3)

    def test_interaction_is_real(self):
        # Two tied high votes individually redundant for max pooling.
        a=[[10,0],[10,0],[1,9]]
        plan=pairs.prepare(a,1,2)
        self.assertEqual(plan[0][1],[0,0,0])
        self.assertEqual(plan[0][3],9)
        self.assertEqual(compare(a,1,2,2)["removed"],[0,1])
        self.assertEqual(compare(a,1,2,1)["status"],"stable")

    def test_limit_is_not_a_certificate(self):
        a=[[9,8],[2,0],[1,0]]
        self.assertEqual(audit.solve(a,1,2,1,0)["status"],"unresolved")
        sol=compare(a,1,2,1)
        self.assertEqual(sol["status"],"stable")
        self.assertGreater(sol["work"]["merges"],0)
        self.assertTrue(sol["tight"])
        with self.assertRaises(Invalid):
            audit.solve(a,1,2,-1)

    def test_weight_independent_and_ties(self):
        compare([],3,3,99)
        compare([[0,0],[1,2]],1,2,2)
        compare([[9,9],[5,7],[5,0]],1,2,3)
        with self.assertRaises(Invalid):
            load_json('{"budget":1,"budget":9}')


@unittest.skipUnless(Path("weights/joint.json").is_file(),"requires released weights")
class LiveInput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from experiments.io import read,stream
        cls.m=read("weights/joint.json")
        cls.model=Model.read("weights/joint.json")
        cls.obs=next(stream("data","dev"))[1]

    def test_certificate_and_attacks(self):
        obs=self.obs[:12]
        p=audit.audit(self.model,obs,2)
        self.assertTrue(checker.verify(self.m,obs,p,2)["valid"])
        for key,value in (("input",""),("model",""),("diagnosis",""),("floor",1000000000),
                          ("scores",[]),("delete",["bad"]),("stable_through",-1),("budget",3),
                          ("tight",[[0,12]]),("status","conclusive"),("after_scores",[1,2])):
            with self.subTest(key=key),self.assertRaises(ValueError):
                checker.verify(self.m,obs,dict(p,**{key:value}),2)
        with self.assertRaises(ValueError):
            checker.verify(self.m,obs[::-1],p,2)
        with self.assertRaises(ValueError):
            checker.verify(dict(self.m,training={}),obs,p,2)

    def test_invalid_trace(self):
        o=copy.deepcopy(self.obs[0])
        first=o["traces"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
        first["endTimeUnixNano"]="0"
        with self.assertRaises(Invalid):
            parse(o)
        with self.assertRaises(Invalid):
            self.model.encode([self.obs[0]]*2)
        with self.assertRaises(ValueError):
            checker.validate_observations([o])

    def test_cap_loss_and_ordinals(self):
        x=self.obs
        full_scores=checker.fresh(self.m,x)
        ids,rows=self.model.encode(x)
        self.assertEqual(list(scores(rows,self.model.rank,len(self.model.services))),full_scores)
        self.assertEqual(checker.fresh(self.m,x[::-1]),full_scores)
        keep,meta=retain(self.model,x,2)
        self.assertEqual(meta["equivalence"],"diagnoses")
        self.assertEqual(meta["bytes"],sum(map(wire_size,keep)))
        tiny,limited=retain(self.model,x,2,cap=0)
        self.assertEqual(tiny,[])
        if keep:
            self.assertEqual(limited["equivalence"],"unresolved")

    def test_native(self):
        from experiments.native import Kernel,Fresh,masks
        ref=Fresh()
        fast=Kernel()
        m=self.m
        c=len(m["services"])
        for obs in ([],self.obs[:1],self.obs[:7],self.obs):
            _,rows=self.model.encode(obs)
            a=fast.worlds(rows,c,m["rank"])
            b,_=ref.worlds(m,obs)
            self.assertEqual(list(a),list(b))
            if len(obs)<=7:
                for i,mask in enumerate(masks(len(rows))):
                    y=checker.fresh(m,[o for j,o in enumerate(obs) if j not in mask])
                    self.assertEqual(y,b[c*i:c*(i+1)])
            answer=audit.solve(rows,m["rank"],c,2)
            fast.time(rows,c,m["rank"],len(answer["removed"]) or 3,reps=1,rounds=1)

if __name__=="__main__":
    unittest.main()
