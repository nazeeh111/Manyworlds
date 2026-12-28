#!/usr/bin/env python3
"""Independent supplementary all-size checker, introduced after the work-limit failures.

A subset with at least r survivors has exactly one list of r leading positions
after deterministic within-channel sorting. Count every suffix by a binomial
coefficient. Does not use Manyworlds, its packed arithmetic or its audit code.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path

from checker import check,number,raw,read,validate_observations
from check_v3 import cast,evaluate,label,spec,first,verify_archive


def local(seq,rank):
    n=len(seq)
    seq=sorted(seq,reverse=True)
    scores=Counter()
    for j in range(min(n+1,rank)):
        for t in combinations(seq,j):
            scores[sum(t),n-j]+=1
    if n>=rank:
        for last in range(rank-1,n):
            prefixes=Counter(sum(p)+seq[last] for p in combinations(seq[:last],rank-1))
            tail=n-last-1
            for score,a in prefixes.items():
                for k in range(tail+1):
                    scores[score,last+1-rank+k]+=a*comb(tail,k)
    check(sum(scores.values())==1<<n,"channel count")
    return scores


def combine(x,y):
    z=Counter()
    for (prefix,k),n in x.items():
        for (suffix,j),m in y.items():
            z[max(prefix,suffix),k+j]+=n*m
    return z


def cardinalities(m,rows,limit=1<<22):
    n,c,r=len(rows),len(m["services"]),m["rank"]
    check(n<=256 and number(limit,0,2**63-1),"unresolved: input or limit")
    groups=[[[] for _ in range(3)] for _ in range(c)]
    for row in rows:
        if row:
            s,h,v=row
            groups[s][h].append(v)
    cost=sum(sum(comb(len(a),j) for j in range(min(r,len(a))+1)) for group in groups for a in group)
    check(cost<=limit,"unresolved: prefix enumeration limit")
    overall=Counter({((0,-c),0):1})
    for s,channels in enumerate(groups):
        by_class=Counter({(0,0):1})
        for seq in channels:
            if seq:
                by_class=combine(by_class,local(seq,r))
        keys={((v,-s if v else -c),j):count for (v,j),count in by_class.items()}
        overall=combine(overall,keys)
    zero=rows.count(None)
    ans=[[0]*(n+1) for _ in range(c+1)]
    for ((v,owner),gone),multiplicity in overall.items():
        for j in range(zero+1):
            ans[-owner][gone+j]+=multiplicity*comb(zero,j)
    check(all(sum(col)==comb(n,k) for k,col in enumerate(zip(*ans))),"total coverage")
    return ans,cost


def verify(m,obs,p,budget,limit=1<<22):
    spec(m)
    ids=validate_observations(obs)
    rows=[cast(m,o) for o in obs]
    matrix,cost=cardinalities(m,rows,limit)
    distances=list(map(first,matrix))
    values=evaluate(m,rows)
    w=label(values)
    name=lambda j: None if j is None else m["services"][j]
    check(number(budget,0,2**31-1),"bad budget")
    expected=dict(format="manyworlds-proof/3",model=sha256(raw(m)).hexdigest(),
                  incident=sha256(raw(obs)).hexdigest(),budget=budget,scores=values,
                  diagnosis=name(w),deleted=[])
    if w is None:
        expected.update(status="unresolved",reason="no positive evidence",certified_through=None)
    else:
        d=min(k for k in distances if k is not None and k>0)
        if d>budget:
            expected.update(status="stable",certified_through=budget)
        else:
            gone=p["deleted"]
            check(type(gone) is list and len(set(gone))==len(gone)==d and set(gone)<=set(ids),"minimum witness IDs")
            scores=evaluate(m,[r for i,r in zip(ids,rows) if i not in gone])
            check(label(scores)!=w,"witness does not change the outcome")
            expected.update(status="flip",certified_through=d-1,deleted=gone,after_scores=scores,after=name(label(scores)))
    check(raw(expected)==raw(p),"proof mismatch")
    return dict(valid=True,status=p["status"],counts=matrix,distances=distances,
                prefixes=cost,worlds=1<<len(obs))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("model")
    p.add_argument("incident")
    p.add_argument("proof")
    p.add_argument("--budget",type=int,required=True)
    p.add_argument("--limit",type=int,default=1<<22)
    p.add_argument("--counts")
    p.add_argument("--archive",type=Path)
    p.add_argument("--cap",type=int)
    a=p.parse_args()
    if (a.archive is None)!=(a.cap is None):
        p.error("--archive and --cap go together")
    try:
        m,obs=read(a.model),read(a.incident)
        result=verify(m,obs,read(a.proof),a.budget,a.limit)
        hist=result.pop("counts")
        if a.counts:
            q=read(a.counts)
            check(q["status"]=="complete" and q["size"]==len(obs) and raw(hist)==raw(q["counts"]),"histogram")
        if a.archive:
            result["archive"]=verify_archive(m,obs,a.archive.read_bytes(),a.cap)
        print(json.dumps(result))
    except (ValueError,TypeError,KeyError,IndexError,OSError,AttributeError) as e:
        p.exit(2,"check failed: "+str(e)+"\n")
