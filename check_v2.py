#!/usr/bin/env python3
"""Check a v2 deletion proof against the raw incident, without Manyworlds.

The input profile, service-level table decoder and canonicalization come from
the standalone v1 reference. This file never imports the model or auditor.
"""
import argparse
from hashlib import sha256
from itertools import combinations
from math import comb

from checker import (check, encode_one, number, raw, read, service,
                     validate_observations, validate_weights)


def spec(m):
    check(m["format"]=="manyworlds/2" and m["channels"] in
          (["any"],["latency","warning","failure"]), "unsupported weights")
    original=dict(m,format="manyworlds/1")
    del original["channels"]
    validate_weights(original)


def ballot(m,obs):
    # Reconstruct symptoms directly from the records, independent of the
    # compressed integer address that routes a vote in the implementation.
    symptoms={}
    if len(m["channels"])==3:
        for group in obs["logs"]["resourceLogs"]:
            s=service(group)
            for sc in group["scopeLogs"]:
                for log in sc["logRecords"]:
                    n=log.get("severityNumber",0)
                    symptoms[s]=max(symptoms.get(s,0),2 if n>=17 else int(n>=13))
        for group in obs["traces"]["resourceSpans"]:
            for sc in group["scopeSpans"]:
                for span in sc["spans"]:
                    if span.get("status",{}).get("code")==2:
                        symptoms[service(group)]=2
    return [(symptoms.get(s,0),v) for s,v in zip(m["services"],encode_one(m,obs))]


def totals(m,rows):
    pools=[[[] for _ in m["channels"]] for _ in m["services"]]
    for row in rows:
        for pool,(channel,vote) in zip(pools,row):
            if vote:
                pool[channel].append(vote)
    return [max(sum(sorted(a,reverse=True)[:m["rank"]]) for a in pool) for pool in pools]


def fresh(m,obs):
    return totals(m,(ballot(m,x) for x in obs))


def choice(values):
    return values.index(max(values))


def safe(m,rows,values,budget,limit=1000000):
    """Try to falsify the safe prefix. Check every necessary mask on fallback."""
    w=choice(values)
    required=max(t+int(j<w) for j,t in enumerate(values) if j!=w)
    if required==0:
        return "tie priority"
    # For each channel count the fewest removals that could take it below
    # the winning threshold. A removed trace cannot pay for two channels.
    spent=0
    for h in range(len(m["channels"])):
        seq=sorted((v for row in rows for k,v in [row[w]] if k==h and v),reverse=True)
        j=0
        while sum(seq[j:j+m["rank"]])>=required:
            j+=1
        spent+=j
    if spent>budget:
        return "threshold"
    # A removed trace with no incumbent vote can be restored. That leaves
    # the incumbent score unchanged and only strengthens the challengers.
    relevant=[i for i,row in enumerate(rows) if row[w][1]>0]
    size=min(budget,len(relevant))
    remaining=limit
    for k in range(1,size+1):
        remaining-=comb(len(relevant),k)
        check(remaining>=0,"unresolved: increase independent --limit")
        for gone in combinations(relevant,k):
            result=totals(m,(r for i,r in enumerate(rows) if i not in gone))
            check(choice(result)==w,"counterexample to claimed safe depth")
    return "enumeration"


def verify(m,obs,p,budget,limit=1000000):
    spec(m)
    ids=validate_observations(obs)
    fields={"format","model","incident","diagnosis","scores","budget","certified_through",
            "deleted","status","work"}
    if p["status"]=="flip":
        fields.update(["after","after_scores"])
    check(set(p)==fields and p["format"]=="manyworlds-proof/2","proof schema")
    check(sha256(raw(m)).hexdigest()==p["model"] and sha256(raw(obs)).hexdigest()==p["incident"],
          "proof refers to different input or weights")
    check(number(budget,0,2**31-1) and number(p["budget"],0,2**31-1) and p["budget"]==budget,
          "wrong budget")
    check(number(limit,0,2**63-1),"invalid check limit")
    work=p["work"]
    check(type(work) is dict and set(work)=={"path","floor_steps","states","rejoins"} and
          work["path"] in ("bound","witness","search") and
          all(number(work[k],0,2**63-1) for k in ("floor_steps","states","rejoins")),
          "malformed diagnostic counters")
    # Work counters are descriptive only. No performance claim is trusted.
    rows=[ballot(m,o) for o in obs]
    scores=totals(m,rows)
    w=choice(scores)
    check(raw(p["scores"])==raw(scores) and p["diagnosis"]==m["services"][w],"base inference")
    depth=p["certified_through"]
    check(number(depth,0,budget),"invalid certified depth")
    gone=p["deleted"]
    check(type(gone) is list and len(set(gone))==len(gone) and set(gone)<=set(ids),"bad witness IDs")
    status=p["status"]
    if status=="flip":
        check(0<len(gone)==depth+1<=budget,"not a minimum-size claim")
        other=fresh(m,[o for i,o in zip(ids,obs) if i not in gone])
        check(choice(other)!=w and raw(other)==raw(p["after_scores"]) and
              p["after"]==m["services"][choice(other)],"witness does not reproduce")
    elif status=="stable":
        check(not gone and depth==budget,"incomplete stability claim")
    else:
        check(status=="unresolved" and not gone and depth<min(budget,len(obs)),"invalid unresolved result")
    method=safe(m,rows,scores,depth,limit)
    return {"valid":True,"status":status,"diagnosis":p["diagnosis"],"certified_through":depth,
            "check":method}


if __name__=="__main__":
    import json
    ap=argparse.ArgumentParser()
    ap.add_argument("weights")
    ap.add_argument("incident")
    ap.add_argument("proof")
    ap.add_argument("--budget",type=int,required=True)
    ap.add_argument("--limit",type=int,default=1000000)
    args=ap.parse_args()
    try:
        print(json.dumps(verify(read(args.weights),read(args.incident),read(args.proof),args.budget,args.limit)))
    except (OSError,ValueError,TypeError,AttributeError,KeyError,IndexError,OverflowError) as err:
        ap.exit(1,"check failed: "+str(err)+"\n")
