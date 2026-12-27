"""Sealed comparison of every singleton and pair, with no access to fault labels."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import time

import checker
from manyworlds import pairs
from manyworlds.audit import audit,solve
from manyworlds.model import Model,winner
from manyworlds.retention import preserve

from .io import read,sha,stream,write
from .native import Fresh,Kernel,masks,count


def require(condition,why):
    if not condition:
        raise AssertionError(why)


def digest_scores(a):
    # Six columns of little-endian int32, one vector per mask.
    import sys,array
    z=array.array("i",a)
    require(z.itemsize==4,"need 32-bit int")
    if sys.byteorder!="little":
        z.byteswap()
    return hashlib.sha256(z.tobytes()).hexdigest()


def check_case(model,m,obs,fast,independent):
    ids,rows=model.encode(obs)
    n=len(rows)
    r=model.rank
    c=len(model.services)
    t=time.perf_counter_ns()
    replay,visits=independent.worlds(m,obs)
    replay_ns=time.perf_counter_ns()-t
    results=fast.worlds(rows,c,r)
    require(bytes(replay)==bytes(results),"fresh versus batched scores")
    require(checker.fresh(m,obs)==replay[:c],"scalar reference")
    plan=pairs.prepare(rows,r,c)
    base=replay[:c]
    w=winner(base)
    for rival in range(c):
        if rival==w:
            continue
        margins,_=pairs.margins(plan,w,rival)
        for depth,(gap,witness) in enumerate(margins):
            values=pairs.world(plan,witness)
            require(values[rival]-values[w]==gap,"group witness")
            lo=(0,1,n+1)[depth]
            hi=(1,n+1,count(n))[depth]
            expected=max(replay[c*j+rival]-replay[c*j+w] for j in range(lo,hi))
            require(gap==expected,"group optimum")
    # Lift each original mask to the archive by intersection. Padding with
    # zero votes lets the same row offsets refer to both worlds.
    projections=[]
    for all_scores in (False,True):
        keep,_,_=preserve(rows,r,c,2,all_scores)
        padding=[[0]*c if i not in keep else v for i,v in enumerate(rows)]
        projections.append(fast.worlds(padding,c,r))
    require(bytes(projections[1])==bytes(replay),"all-score archive")
    flips=[[],[]]
    num=0
    for j,mask in enumerate(masks(n)):
        num+=1
        val=replay[j*c:(j+1)*c]
        require(pairs.world(plan,mask)==val,"Python rank update disagrees with fresh")
        label=winner(val)
        require(winner(projections[0][j*c:(j+1)*c])==label,"projection label")
        if label!=w:
            flips[len(mask)-1].append(list(mask))
    require(num==count(n),"coverage")
    t=time.perf_counter_ns()
    cert=audit(model,obs,2)
    audit_ns=time.perf_counter_ns()-t
    t=time.perf_counter_ns()
    checker.verify(m,obs,cert,2)
    checker_ns=time.perf_counter_ns()-t
    d=1 if flips[0] else 2 if flips[1] else None
    require(cert["status"]==("flip" if d else "stable"),"proof result")
    if d:
        require(sorted(ids.index(x) for x in cert["delete"]) in flips[d-1],"minimum witness")
    deeper={}
    for k in (4,8):
        result=solve(rows,r,c,k)
        proof=audit(model,obs,k)
        checker.verify(m,obs,proof,k)
        deeper[str(k)]={"status":result["status"],"through":result["through"],"work":result["work"]}
    return {"proof":cert,"single_flips":flips[0],"pair_flips":flips[1],
            "worlds":num,"reencoded":visits,"fresh_matrix_sha256":digest_scores(replay),
            "audit_ns":audit_ns,"check_ns":checker_ns,"fresh_ns":replay_ns,"deeper":deeper}


def run(folder,weights,out,split,limit=None,start=0,step=1):
    model=Model.read(weights)
    m=read(weights)
    fast,independent=Kernel(),Fresh()
    manifest=read(folder/f"{split}.capture.json")
    receipt=out/"checks"
    receipt.mkdir(exist_ok=True,parents=True)
    seal=sha(folder/"freeze.json") if split=="test" else None
    seen=set()
    for i,(key,obs) in enumerate(stream(folder,split)):
        if limit and i>=limit:
            break
        if i%step!=start:
            continue
        require(key==f"{split}-{i:04d}" and len(obs)==48,"unexpected sampling frame")
        target=receipt/(key+".json")
        identity=dict(id=key,freeze=seal,telemetry=manifest["raw_sha256"],model=model.fingerprint)
        if target.exists():
            existing=read(target)
            require(all(existing[k]==v for k,v in identity.items()) and existing["worlds"]==count(48),"bad checkpoint")
            checker.verify(m,obs,existing["proof"],2)
        else:
            result=check_case(model,m,obs,fast,independent)
            write(target,dict(**identity,**result))
        seen.add(key)
        if (i-start)%(12*step)==0:
            print("validated",key,"including every pair",flush=True)
    if not limit:
        require(len(seen)==len(range(start,manifest["count"],step)),"incomplete shard")


def summary(out,folder):
    from .freeze import verify
    verify()
    rows=[]
    meta=read(folder/"test.capture.json")
    for i in range(384):
        key=f"test-{i:04d}"
        item=read(out/"checks"/(key+".json"))
        require(item["id"]==key and item["freeze"]==sha(folder/"freeze.json") and
                item["telemetry"]==meta["raw_sha256"] and item["worlds"]==1177,"incomplete or mixed receipts")
        rows.append(item)
    obj={"cases":len(rows),"worlds":sum(q["worlds"] for q in rows),"singles":48*len(rows),
         "pairs":1128*len(rows),"raw_survivors_reencoded":sum(q["reencoded"] for q in rows),
         "mismatched_scores":0,"mismatched_proofs":0,"projection_label_mismatches":0,
         "all_scores_mismatches":0,"minimum":dict(Counter(q["proof"]["stable_through"]+1 if q["proof"]["status"]=="flip" else "stable" for q in rows)),
         "unique_pair_cases":[q["id"] for q in rows if not q["single_flips"] and len(q["pair_flips"])==1]}
    obj["minimum"]={str(k):v for k,v in obj["minimum"].items()}
    write(out/"challenge.json",obj)
    print(obj)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--model",type=Path,default=Path("weights/joint.json"))
    ap.add_argument("--out",type=Path,default=Path("results"))
    ap.add_argument("--split",choices=["dev","test"],default="test")
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    ap.add_argument("--max",type=int)
    ap.add_argument("--summary",action="store_true")
    args=ap.parse_args()
    if args.summary:
        summary(args.out,args.data)
    else:
        run(args.data,args.model,args.out,args.split,args.max,args.start,args.step)
