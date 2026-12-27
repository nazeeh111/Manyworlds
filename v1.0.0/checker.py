#!/usr/bin/env python3
"""Independent, standard-library proof checker and fresh inference reference.

This file deliberately imports no manyworlds or experiment code. It reads the
raw OTLP JSON, not exported features or auditor states. Check the weight file
against the release manifest before accepting a certificate from a third party.
"""
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path
import sys


def check(ok, why):
    if not ok:
        raise ValueError(why)


def raw(x):
    return json.dumps(x,allow_nan=False,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")


def read(path):
    def obj(items):
        d = {}
        for k,v in items:
            check(k not in d,"repeated key")
            d[k]=v
        return d
    return json.loads(Path(path).read_bytes(),object_pairs_hook=obj)


def number(x,lo,hi):
    return type(x) is int and lo<=x<=hi


def validate_weights(m):
    check(set(m)=={"format","services","rank","cuts_ns","votes","training"} and
          m["format"]=="manyworlds/1","weight schema")
    names = m["services"]
    check(type(names) is list and 2<=len(names)<=64 and
          all(type(t) is str and t and t!="gateway" for t in names) and names==sorted(set(names)),"service order")
    check(number(m["rank"],1,64),"rank")
    check(set(m["cuts_ns"])==set(names),"reference coverage")
    for a in m["cuts_ns"].values():
        check(type(a) is list and len(a)==23 and all(number(b,0,2**64-1) for b in a)
              and all(j>i for i,j in zip(a,a[1:])),"reference thresholds")
    table=m["votes"]
    check(type(table) is list and len(table)==4609 and table[0]==0 and
          all(number(v,0,4095) for v in table),"vote table")


def service(group):
    v = [attr["value"]["stringValue"] for attr in group["resource"]["attributes"] if attr["key"]=="service.name"]
    check(len(v)==1 and type(v[0]) is str and v[0],"service.name")
    return v[0]


def validate_observations(observations):
    check(type(observations) is list,"observation list")
    ids=[]
    for obs in observations:
        check(set(obs)=={"traces","logs"},"unit format")
        tid=None
        spans={}
        parents=set()
        for group in obs["traces"]["resourceSpans"]:
            name=service(group)
            for sc in group["scopeSpans"]:
                for row in sc["spans"]:
                    if tid is None:
                        tid=row["traceId"]
                        check(re.fullmatch("[a-f0-9]{32}",tid) and int(tid,16),"trace ID")
                    check(row["traceId"]==tid,"multiple trace IDs")
                    sid=row["spanId"]
                    check(re.fullmatch("[a-f0-9]{16}",sid) and int(sid,16) and sid not in spans,"span ID")
                    spans[sid]=name
                    if row.get("parentSpanId"):
                        parent=row["parentSpanId"]
                        check(parent!=sid,"self-parent")
                        parents.add(parent)
                    for k in ("startTimeUnixNano","endTimeUnixNano"):
                        check(re.fullmatch("[0-9]{1,20}",row[k]),"timestamp encoding")
                    check(0<int(row["startTimeUnixNano"])<=int(row["endTimeUnixNano"])<2**64,"times")
                    check(number(row.get("status",{}).get("code",0),0,2),"status")
        check(spans and not parents.difference(spans),"incomplete trace")
        for group in obs["logs"]["resourceLogs"]:
            name=service(group)
            for sc in group["scopeLogs"]:
                for row in sc["logRecords"]:
                    check(row["traceId"]==tid and spans.get(row["spanId"])==name,"unlinked log")
                    check(number(row.get("severityNumber",0),0,24),"severity")
        ids.append(tid)
    check(len(set(ids))==len(ids),"repeated observation")
    return ids


def encode_one(m,obs):
    # Service order never depends on the survivors of a deletion.
    elapsed={}
    warning={}
    errors=set()
    for group in obs["traces"]["resourceSpans"]:
        host=service(group)
        for sc in group["scopeSpans"]:
            for row in sc["spans"]:
                dt=int(row["endTimeUnixNano"])-int(row["startTimeUnixNano"])
                elapsed[host]=max(dt,elapsed.get(host,0))
                if row.get("status",{}).get("code")==2:
                    errors.add(host)
    for group in obs["logs"]["resourceLogs"]:
        host=service(group)
        for sc in group["scopeLogs"]:
            for row in sc["logRecords"]:
                severity=row.get("severityNumber",0)
                if severity>=13:
                    warning[host]=max(warning.get(host,0),2 if severity>=17 else 1)
    bins={}
    for host,cuts in m["cuts_ns"].items():
        if host in elapsed:
            t=elapsed[host]
            bins[host]=sum(t>=x for x in cuts)
    out=[]
    for host in m["services"]:
        if host not in bins:
            out.append(0)
            continue
        other=0
        bad=False
        for name,level in bins.items():
            if name!=host:
                other=max(other,level)
                if name in errors or name in warning:
                    bad=True
        # Expanded strides, independent of the training mixed-radix loop.
        pos=(1+192*bins[host]+24*(other//3)+12*(host in errors)+4*warning.get(host,0)
             +2*bad+("gateway" in errors))
        out.append(m["votes"][pos])
    return out


def fresh(m,observations):
    """Re-encode every survivor on every invocation. No cross-world state."""
    cols=[[] for _ in m["services"]]
    for obs in observations:
        for dest,value in zip(cols,encode_one(m,obs)):
            dest.append(value)
    return [sum(sorted(values,reverse=True)[:m["rank"]]) for values in cols]


def dual(rows,w,c,r,k):
    """Max c-w margin under <= k removals, without the auditor's prefix lemma.

    Write top_r(w) as the minimum over h of r*h + sum(max(w-h,0)).
    For a fixed h, process rows in decreasing c order. Only d, the number
    deleted so far, is needed to know whether the next c vote counts.
    """
    order=sorted(rows,key=lambda v:v[c],reverse=True)
    values=sorted((v[w] for v in order),reverse=True)+[0]*(r+k)
    thresholds=set(values[r-1:r+k])
    best=-10**18
    for h in thresholds:
        tail=[-r*h]
        for i,vec in enumerate(order):
            penalty=max(0,vec[w]-h)
            nxt=[]
            for d in range(min(i+1,k)+1):
                keep=tail[d]-penalty+(vec[c] if i-d<r else 0) if d<len(tail) else -10**18
                nxt.append(max(keep,tail[d-1]) if d else keep)
            tail=nxt
        best=max(best,max(tail))
    return best


def verify(m,obs,p,expected_budget=None):
    validate_weights(m)
    ids=validate_observations(obs)
    check(set(p)=={"format","model","input","budget","effective_budget","diagnosis","scores",
                   "status","stable_through","floor","tight","delete","after_scores","new_diagnosis"}
          and p["format"]=="manyworlds-proof/1","proof schema")
    check(p["model"]==sha256(raw(m)).hexdigest() and p["input"]==sha256(raw(obs)).hexdigest(),"input or model binding")
    b=p["budget"]
    check(number(b,0,2**31-1) and (expected_budget is None or expected_budget==b),"requested budget")
    limit=min(len(obs),b)
    t=p["stable_through"]
    check(number(t,0,limit) and number(p["effective_budget"],limit,limit),"proof depth")
    base=fresh(m,obs)
    w=base.index(max(base))
    check(raw(base)==raw(p["scores"]) and p["diagnosis"]==m["services"][w],"base diagnosis")
    # Every order statistic after t deletions dominates its (i+t)-th original.
    rows=[encode_one(m,o) for o in obs]
    rank=m["rank"]
    floor=sum(sorted([a[w] for a in rows],reverse=True)[t:t+rank])
    check(number(p["floor"],floor,floor),"floor")
    hard=[]
    for c,value in enumerate(base):
        if c==w:
            continue
        allowed=-1 if c<w else 0
        if value-floor>allowed:
            gap=dual(rows,w,c,rank,t)
            check(gap<=allowed,"unjustified stability")
            hard.append([c,gap])
    check(raw(hard)==raw(p["tight"]),"tight margins")
    removed=p["delete"]
    check(type(removed) is list and len(set(removed))==len(removed) and set(removed)<=set(ids),"witness IDs")
    if p["status"]=="flip":
        check(len(removed)==t+1<=limit,"minimality depth")
        after=fresh(m,[o for tid,o in zip(ids,obs) if tid not in removed])
        alt=after.index(max(after))
        check(alt!=w and raw(after)==raw(p["after_scores"]) and p["new_diagnosis"]==m["services"][alt],"witness replay")
    else:
        check(not removed and p["after_scores"] is None and p["new_diagnosis"] is None,"unexpected witness")
        check((p["status"]=="stable" and t==limit) or (p["status"]=="unresolved" and t<limit),"incomplete coverage")
    return {"valid":True,"status":p["status"],"certified_through":t,"diagnosis":p["diagnosis"]}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("weights")
    ap.add_argument("incident")
    ap.add_argument("proof")
    ap.add_argument("--budget",type=int,required=True)
    args=ap.parse_args()
    try:
        print(json.dumps(verify(read(args.weights),read(args.incident),read(args.proof),args.budget)))
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError,OSError) as exc:
        print("invalid proof or input:",exc,file=sys.stderr)
        sys.exit(1)
