#!/usr/bin/env python3
"""Independent checker for partial restoration and minimum retained bytes.

A lower-bound proof consists solely of bad completions. Any valid archive
must intersect each recorded omission. No optimization code is imported.
"""
import argparse
from functools import lru_cache
from hashlib import sha256
import itertools
import json
from pathlib import Path

from check_v2 import ballot, choice, spec
from checker import check, number, raw, read, validate_observations

PROFILE="manyworlds-restoration/1"


def atoms(x):
    while x:
        y=x & -x
        yield y
        x^=y


def mask(positions,n):
    check(type(positions) is list and all(number(x,0,n-1) for x in positions)
          and positions==sorted(set(positions)), "invalid trace positions")
    return sum(1<<i for i in positions)


def minimum_cost(edges,prices):
    """Exact weighted transversal by a recurrence on unmet clauses."""
    @lru_cache(maxsize=300000)
    def opt(todo):
        if not todo:
            return 0
        return min(prices[b]+opt(tuple(s for s in todo if not s & b)) for b in atoms(todo[0]))
    return opt(tuple(sorted(set(edges),key=lambda s:(s.bit_count(),s))))


class Verifier:
    def __init__(self,m,obs,budget):
        spec(m)
        self.ids=validate_observations(obs)
        check(number(budget,0,2) and len(obs)<=128,"independent archive profile")
        self.model=sha256(raw(m)).hexdigest()
        self.incident=sha256(raw(obs)).hexdigest()
        self.budget=budget
        self.rank=m["rank"]
        self.prices={1<<j:sum(len(raw(part)) for part in o.values()) for j,o in enumerate(obs)}
        self.all=sum(self.prices)
        self.cols=[[[] for _ in m["channels"]] for _ in m["services"]]
        self.support=[0]*len(self.cols)
        for i,x in enumerate(obs):
            for c,(h,value) in enumerate(ballot(m,x)):
                if value:
                    self.cols[c][h].append((1<<i,value))
                    self.support[c]|=1<<i
        self.cache=[{} for _ in self.cols]
        self.worlds=[]
        self.reference={}
        # The checker visits every singleton and pair. The archive optimizer
        # uses a different support-restricted search and a different reduction.
        for k in range(budget+1):
            for items in itertools.combinations(self.prices,k):
                d=sum(items)
                scores=self.scores(self.all^d)
                w=choice(scores)
                threshold=max(v+int(j<w) for j,v in enumerate(scores) if j!=w)
                self.reference[d]=w,scores
                self.worlds.append((max(threshold,int(scores[w]>0)),w,d))
        self.worlds.sort(reverse=True)

    def score(self,c,x):
        x=x & self.support[c]
        memo=self.cache[c]
        if x not in memo:
            memo[x]=max(sum(sorted((v for b,v in col if b&x),reverse=True)[:self.rank])
                        for col in self.cols[c])
        return memo[x]

    def scores(self,x):
        return [self.score(c,x) for c in range(len(self.cols))]

    def bad(self,d,e):
        w,before=self.reference[d]
        after=self.scores(self.all & ~(d|e))
        return choice(after)!=w or (before[w]>0 and after[w]==0)

    def counterexample(self,archive):
        """Try every wayside completion that can benefit a challenger."""
        for need,w,d in self.worlds:
            surviving=archive & ~d
            if self.score(w,surviving)>=need:
                continue
            # Restore everything that cannot increase the required label.
            absent=self.support[w] & ~(archive|d)
            if self.bad(d,absent):
                return d,absent
            # If a completion beats w, return only its useful shared votes.
            # Each challenger needs at most r of those to keep its score.
            for c,cols in enumerate(self.cols):
                if c==w:
                    continue
                for col in cols:
                    possible=[b for b,_ in col if b & absent]
                    for j in range(1,min(self.rank,len(possible))+1):
                        for keep in itertools.combinations(possible,j):
                            e=absent ^ sum(keep)
                            if self.bad(d,e):
                                return d,e
        return None

    def obstruction(self,d,e):
        w,_=self.reference[d]
        def value(b):
            return self.score(w,b)
        for b in sorted(atoms(e),key=value):
            if self.bad(d,e^b):
                e^=b
        return e

    def lower_bound(self,amount,limit):
        """Build a witness family by looking for a cheaper valid solution."""
        clauses={}
        steps=0

        def explore(chosen,available,cost):
            nonlocal steps
            if cost>=amount:
                return
            steps+=1
            check(steps<=limit,"unresolved: increase receipt generation limit")
            options=None
            for e in clauses:
                if e & chosen:
                    continue
                new=e & available
                if not new:
                    return
                if options is None or new.bit_count()<options.bit_count():
                    options=new
            if options is None:
                pair=self.counterexample(chosen)
                check(pair is not None,"cheaper feasible archive found")
                d,e=pair
                e=self.obstruction(d,e)
                check(e and not (chosen & e),"invalid generated omission")
                clauses[e]=d
                options=e & available
            for b in sorted(atoms(options),key=self.prices.get):
                available^=b
                explore(chosen|b,available,cost+self.prices[b])
        explore(0,self.all,0)
        return [[clauses[e],e] for e in sorted(clauses)]

    def cost(self,a):
        return sum(self.prices[b] for b in atoms(a))

    def make(self,kept,optimal=True,limit=500000):
        a=mask(kept,len(self.ids))
        check(self.counterexample(a) is None,"invalid partial-restoration claim")
        amount=self.cost(a)
        pairs=self.lower_bound(amount,limit) if optimal else []
        return dict(format=PROFILE,model=self.model,incident=self.incident,budget=self.budget,
                    kept=kept,bytes=amount,minimum_bytes=optimal,obstructions=pairs)

    def verify(self,proof,minimum=False):
        check(set(proof)=={"format","model","incident","budget","kept","bytes","minimum_bytes","obstructions"}
              and proof["format"]==PROFILE,"bad receipt schema")
        check(proof["model"]==self.model and proof["incident"]==self.incident and
              number(proof["budget"],0,2) and proof["budget"]==self.budget,"receipt binding")
        a=mask(proof["kept"],len(self.ids))
        check(number(proof["bytes"],0,2**63-1) and self.cost(a)==proof["bytes"],"incorrect byte count")
        check(type(proof["minimum_bytes"]) is bool and type(proof["obstructions"]) is list,
              "malformed minimum claim")
        check(not minimum or proof["minimum_bytes"],"missing minimum claim")
        check(self.counterexample(a) is None,"unsafe archive")
        edges=set()
        for pair in proof["obstructions"]:
            check(type(pair) is list and len(pair)==2,"malformed obstruction")
            d,e=pair
            check(number(d,0,self.all) and d in self.reference and number(e,1,self.all)
                  and not e & d and e & a and self.bad(d,e),"invalid obstruction")
            edges.add(e)
        if proof["minimum_bytes"]:
            check(minimum_cost(edges,self.prices)==self.cost(a),"insufficient lower bound")
        return dict(valid=True,bytes=self.cost(a),minimum_bytes=proof["minimum_bytes"],
                    masks=len(self.worlds),obstructions=len(edges))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("weights")
    ap.add_argument("incident")
    ap.add_argument("receipt")
    ap.add_argument("--budget",type=int,required=True)
    ap.add_argument("--minimum",action="store_true",help="require an optimality proof")
    ap.add_argument("--make",type=Path,metavar="KEPT",help="make a new receipt from a sorted JSON index list")
    ap.add_argument("--limit",type=int,default=500000)
    args=ap.parse_args()
    try:
        engine=Verifier(read(args.weights),read(args.incident),args.budget)
        if args.make:
            obj=engine.make(read(args.make),args.minimum,args.limit)
            with Path(args.receipt).open("x") as f:
                f.write(json.dumps(obj,indent=2)+"\n")
        print(json.dumps(engine.verify(read(args.receipt),args.minimum)))
    except (OSError,ValueError,TypeError,AttributeError,KeyError,IndexError,OverflowError,RecursionError) as exc:
        ap.exit(1,"check failed: "+str(exc)+"\n")
