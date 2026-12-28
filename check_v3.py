#!/usr/bin/env python3
"""Read-only checker for Manyworlds 3. Imports no Manyworlds code.

Enumerate surviving subsets within one service at a time and combine explicit
(score, owner, number removed) histograms. Unlike the model's radix counter,
there are no packed coefficients or generating function sweeps.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path

from checker import check, number, raw, read, validate_observations, validate_weights
from check_v2 import ballot


def spec(model):
    m=model.copy()
    check(m.pop("format")=="manyworlds/3" and m.pop("routing")=="unique-largest-or-zero" and
          m.pop("channels")==["latency","warning","failure"],"unknown model")
    validate_weights(dict(m,format="manyworlds/1"))
    check(m["rank"]>=2 and max(m["votes"])<64,"profile")


def cast(model,observation):
    original=ballot(model,observation)
    best=max(w for h,w in original)
    which=[(s,h,w) for s,(h,w) in enumerate(original) if w and w==best]
    return which[0] if len(which)==1 else None


def evaluate(m,rows):
    values=[0]*len(m["services"])
    groups={}
    for v in rows:
        if v:
            c,h,w=v
            groups.setdefault((c,h),[]).append(w)
    for (c,h),a in groups.items():
        values[c]=max(values[c],sum(sorted(a)[-m["rank"]:]))
    return values


def label(v):
    return v.index(max(v)) if any(v) else None


def mass(m,rows,limit=1<<21):
    """Verify the exact coefficient of every class at every deletion size."""
    n=len(rows)
    c=len(m["services"])
    groups=[[v for v in rows if v and v[0]==i] for i in range(c)]
    work=sum(1<<len(a) for a in groups)
    check(number(limit,0,2**63-1) and work<=limit,"unresolved: local enumeration limit")
    cross=Counter({(0,c,0):1})
    for s,group in enumerate(groups):
        if not group:
            continue
        scores=Counter()
        for k in range(len(group)+1):
            for subset in combinations(group,k):
                scores[evaluate(m,subset)[s],len(group)-k]+=1
        nxt=Counter()
        for (score,incumbent,d),count in cross.items():
            for (candidate,gone),weight in scores.items():
                # Process services in tie priority. A tie never displaces an incumbent.
                key=(candidate,s,d+gone) if candidate>score else (score,incumbent,d+gone)
                nxt[key]+=count*weight
        cross=nxt
    zero=rows.count(None)
    ans=[[0]*(n+1) for _ in range(c+1)]
    for (value,service,d),count in cross.items():
        for k in range(zero+1):
            ans[service][d+k]+=count*comb(zero,k)
    check(all(sum(col)==comb(n,k) for k,col in enumerate(zip(*ans))),"incomplete counts")
    return ans,work


def first(row):
    return next((k for k,n in enumerate(row) if n),None)


def verify(m,obs,proof,budget,limit=1<<21):
    spec(m)
    ids=validate_observations(obs)
    rows=[cast(m,o) for o in obs]
    values=evaluate(m,rows)
    winner=label(values)
    check(number(budget,0,2**31-1) and number(proof["budget"],0,2**31-1) and proof["budget"]==budget,
          "wrong budget")
    check(proof["model"]==sha256(raw(m)).hexdigest() and proof["incident"]==sha256(raw(obs)).hexdigest(),
          "model or incident mismatch")
    check(proof["format"]=="manyworlds-proof/3" and raw(proof["scores"])==raw(values),"base mismatch")
    check(proof["diagnosis"]==(m["services"][winner] if winner is not None else None),"wrong owner")
    fields={"format","model","incident","diagnosis","budget","scores","deleted","status","certified_through"}
    hist,work=mass(m,rows,limit)
    distances=list(map(first,hist))
    changes=[d for d in distances if d is not None and d>0]
    if winner is None:
        check(proof["status"]=="unresolved" and proof["certified_through"] is None and
              proof["deleted"]==[] and proof["reason"]=="no positive evidence","no evidence")
        fields.add("reason")
    else:
        d=min(changes)
        safe=min(budget,d-1)
        check(number(proof["certified_through"],0,budget) and proof["certified_through"]==safe,
              "unsafe certificate")
        if d<=budget:
            deleted=proof["deleted"]
            check(proof["status"]=="flip" and type(deleted) is list and len(deleted)==len(set(deleted))==d
                  and set(deleted)<=set(ids),"not a minimum deletion")
            # Rebuild the witness from the raw observations.
            after=evaluate(m,[cast(m,o) for i,o in zip(ids,obs) if i not in deleted])
            w=label(after)
            check(w!=winner and proof["after"]==(m["services"][w] if w is not None else None)
                  and raw(proof["after_scores"])==raw(after),"witness did not reverse")
            fields.update(("after","after_scores"))
        else:
            check(proof["status"]=="stable" and proof["deleted"]==[],"stability")
    check(set(proof)==fields,"proof fields")
    return dict(valid=True,status=proof["status"],distances=distances,counts=hist,
                local_assignments=work,worlds=1<<len(obs))


def read_frame(m,obs,frame):
    """Parse the binary archive independently, without trusting its checksum."""
    spec(m)
    ids=validate_observations(obs)
    check(len(frame)>=105 and frame[:5]==b"MW3C\1","format")
    check(frame[5:37]==sha256(raw(m)).digest() and frame[37:69]==sha256(raw(obs)).digest(),"binding")
    check(int.from_bytes(frame[69:73],"big")==len(obs) and sha256(frame[:-32]).digest()==frame[-32:],
          "size or file hash")
    offset=73
    rows=[]
    keep=[]
    for j,tid in enumerate(ids):
        flag=frame[offset]
        offset+=1
        if flag==2:
            for name in ("traces","logs"):
                data=raw(obs[j][name])
                word=0 if name=="traces" else 4
                check(int.from_bytes(frame[offset+word:offset+word+4],"big")==len(data),"raw length")
            offset+=8
            for name in ("traces","logs"):
                data=raw(obs[j][name])
                check(frame[offset:offset+len(data)]==data,"raw contents")
                offset+=len(data)
            keep.append(j)
            rows.append(cast(m,obs[j]))
        else:
            check(flag in (0,1) and frame[offset:offset+16].hex()==tid,"trace binding")
            offset+=16
            if flag:
                owner=frame[offset]
                symptom,score=divmod(frame[offset+1],64)
                check(owner<len(m["services"]) and symptom<3 and score,"invalid record")
                rows.append((owner,symptom,score))
                offset+=2
            else:
                rows.append(None)
    check(offset==len(frame)-32,"trailing bytes")
    return rows,keep


def verify_archive(m,obs,frame,cap):
    check(number(cap,0,2**63-1) and len(frame)<=cap,"byte cap exceeded")
    other,keep=read_frame(m,obs,frame)
    source=[cast(m,o) for o in obs]
    # One- and two-survivor scores identify all weights and the same-channel
    # relation. Names of channels do not matter for this equivalence claim.
    for size in (0,1,2):
        for subset in combinations(range(len(obs)),size):
            check(evaluate(m,[source[i] for i in subset])==evaluate(m,[other[i] for i in subset]),
                  "counterexample to all-subset score equivalence")
    # The released format additionally promises faithful channel IDs.
    check(source==other,"channel mismatch")
    return dict(valid=True,bytes=len(frame),sha256=sha256(frame).hexdigest(),raw=keep,
                basis=1+len(obs)+comb(len(obs),2),worlds=1<<len(obs))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("model")
    p.add_argument("incident")
    p.add_argument("proof")
    p.add_argument("--budget",required=True,type=int)
    p.add_argument("--limit",type=int,default=1<<21)
    p.add_argument("--counts",help="also compare all cardinalities to a spectrum JSON file")
    p.add_argument("--archive",type=Path)
    p.add_argument("--cap",type=int)
    a=p.parse_args()
    if (a.archive is None)!=(a.cap is None):
        p.error("--archive and --cap must be supplied together")
    try:
        m,obs=read(a.model),read(a.incident)
        result=verify(m,obs,read(a.proof),a.budget,a.limit)
        hist=result.pop("counts")
        if a.counts:
            claimed=read(a.counts)
            check(claimed["status"]=="complete" and raw(claimed["counts"])==raw(hist)
                  and number(claimed["size"],len(obs),len(obs)),"distribution mismatch")
        if a.archive:
            result["archive"]=verify_archive(m,obs,a.archive.read_bytes(),a.cap)
        print(json.dumps(result))
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OSError,OverflowError) as exc:
        p.exit(2,"check failed: "+str(exc)+"\n")


if __name__=="__main__":
    main()
