#!/usr/bin/env python3
"""Read-only primal and dual checker for Manyworlds loss probabilities.

Independently evaluates the raw input. Does not import the solver, the deployed
package, the pricing routine, a numerical optimizer or a floating-point library.
"""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from math import comb

from checker import check,raw,read,validate_observations,number
from check_v3 import cast,evaluate,label,spec


def minimum(table,key,x):
    if key not in table or x<table[key]:
        table[key]=x


def combine(a,b):
    out={}
    for (i,v),x in a.items():
        for (j,u),y in b.items():
            minimum(out,(i+j,max(v,u)),x+y)
    return out


def price_test(m,rows,weights,limit):
    """Directly enumerate local survivor sets. Combine by service, then roster."""
    groups=defaultdict(list)
    idle=0
    for r in rows:
        if r:
            groups[r[:2]].append((r[2],weights[r]))
        else:
            idle+=1
    work=sum(1<<len(seq) for seq in groups.values())
    check(work<=limit,"unresolved: independent price check exceeds local subset limit")
    board={(0,(0,0)):0}
    for s in range(len(m["services"])):
        service={(0,0):0}
        for h in range(3):
            cells=groups.get((s,h))
            if not cells:
                continue
            cost=sum(x for v,x in cells)
            table={}
            for i in range(len(cells)+1):
                for subset in combinations(cells,i):
                    score=sum(sorted(v for v,x in subset)[-m["rank"]:])
                    minimum(table,(len(cells)-i,score),cost-sum(x for v,x in subset))
            service=combine(service,table)
        board=combine(board,{(k,(score,-s if score else 0)):x for (k,score),x in service.items()})
    base=label(evaluate(m,rows))
    final={}
    for (k,(score,priority)),value in board.items():
        changed=int(((-priority) if score else None)!=base)
        for z in range(idle+1):
            minimum(final,(k+z,changed),value+z*weights.get(None,0))
    check({k for k,f in final}==set(range(len(rows)+1)),"incomplete size check")
    return final,work


def vector(v,n):
    return type(v) is list and len(v)==n and all(type(a) is int for a in v)


def endpoint(m,rows,p,direction,types,sizes,claim,limit):
    check(set(claim)=={"rate","denominator","atoms","scale","by_size","prices","pivots"},"unknown fields")
    n=len(rows)
    width=len(types)
    base=label(evaluate(m,rows))
    D,scale=claim["denominator"],claim["scale"]
    check(type(D) is int and D>0 and type(scale) is int and scale>0,"bad scales")
    prices=claim["prices"]
    constants=claim["by_size"]
    check(vector(prices,width) and vector(constants,n+1) and number(claim["pivots"],0,2**31-1),"malformed prices")
    check(type(claim["atoms"]) is list and 1<=len(claim["atoms"])<=n+width,"basis size")
    mass=[0]*(n+1)
    dropped=[0]*width
    changes=0
    for amounts,weight in claim["atoms"]:
        check(vector(amounts,width) and all(0<=a<=b for a,b in zip(amounts,sizes)) and
              number(weight,1,D),"invalid mixture")
        k=sum(amounts)
        mass[k]+=weight
        for j,z in enumerate(amounts):
            dropped[j]+=z*weight
        remaining=[r for r,s,z in zip(types,sizes,amounts) for i in range(s-z)]
        flip=int(label(evaluate(m,remaining))!=base)
        changes+=weight*flip
        check(constants[k]+sum(q*x for q,x in zip(amounts,prices))==direction*flip*scale,
              "a support point misses the dual bound")
    # Each mixture component is uniform over within-type permutations.
    # Checking expected deletion counts therefore checks each trace's marginal.
    check(sum(mass)==D and all(Fraction(x,D)==p*s for x,s in zip(dropped,sizes)),"incorrect marginals")
    check(all(Fraction(x,D)==comb(n,k)*p**k*(1-p)**(n-k) for k,x in enumerate(mass)),
          "incorrect deletion histogram")
    check(str(Fraction(changes,D))==claim["rate"],"wrong endpoint")
    table,work=price_test(m,rows,dict(zip(types,prices)),limit)
    check(all(constants[k]+v>=direction*flip*scale for (k,flip),v in table.items()),"violated dual inequality")
    return dict(rate=claim["rate"],mixture=len(claim["atoms"]),local_subsets=work)


def check_rows(m,rows,source,cert,loss,limit=1<<21):
    p=Fraction(loss)
    check(0<p<1 and p.denominator<=1000000 and len(rows)<=48 and number(limit,0,2**63-1),"profile")
    w=label(evaluate(m,rows))
    check(w is not None,"no supported starting point")
    known=Counter(rows)
    types=sorted(known,key=lambda r:(r[0],r[1],-r[2]) if r else (len(m["services"]),0,0))
    sizes=[known[t] for t in types]
    expected=dict(format="manyworlds-dependence/1",status="complete",loss=str(p),size=len(rows),
                  model=sha256(raw(m)).hexdigest(),diagnosis=m["services"][w],source=source,
                  ballots=sha256(raw(rows)).hexdigest(),types=types,sizes=sizes)
    check(raw({k:v for k,v in cert.items() if k not in ("upper","lower")})==raw(expected),"incorrect binding")
    low=endpoint(m,rows,p,-1,types,sizes,cert["lower"],limit)
    high=endpoint(m,rows,p,1,types,sizes,cert["upper"],limit)
    check(Fraction(low["rate"])<=Fraction(high["rate"]),"inverted interval")
    return dict(valid=True,loss=str(p),lower=low,upper=high)


def verify(m,observations,cert,loss,limit=1<<21):
    spec(m)
    validate_observations(observations)
    rows=[cast(m,o) for o in observations]
    return check_rows(m,rows,sha256(raw(observations)).hexdigest(),cert,loss,limit)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("incident")
    p.add_argument("certificate")
    p.add_argument("--loss",type=Fraction,required=True)
    p.add_argument("--limit",type=int,default=1<<21)
    a=p.parse_args()
    try:
        print(json.dumps(verify(read(a.model),read(a.incident),read(a.certificate),a.loss,a.limit)))
    except (AttributeError,IndexError,ValueError,OverflowError,KeyError,TypeError,OSError) as e:
        p.exit(2,"cannot certify bounds: "+str(e)+"\n")
