"""Label-blind replay. This runner has no access to the fault assignment API."""
import argparse
from collections import Counter
from pathlib import Path
from time import perf_counter_ns as clock

import check_v2
from check_archive import Verifier
from experiments.challenge import digest_scores, require
from experiments.io import read, sha, stream, write
from experiments.native import count, masks
from manyworlds.model import winner, wire_size
from manyworlds.v2.archive import optimize
from manyworlds.v2.audit import audit
from manyworlds.v2.model import Model
from .native import Kernel, Reference

DATA=Path("v2/data")
WEIGHTS=Path("v2/weights/joint.json")
RUN=Path(".work/v2-run")


def compare(model,m,obs,fast,reference):
    ids,rows=model.encode(obs)
    n,c=len(obs),len(model.services)
    sizes=list(map(wire_size,obs))
    t=clock()
    full,visits=reference.worlds(m,obs)
    fresh_ns=clock()-t
    table=fast.worlds(model,rows)
    require(bytes(full)==bytes(table),"every full score must match fresh inference")
    require(check_v2.fresh(m,obs)==full[:c],"raw Python forward")
    t=clock()
    proof=audit(model,obs)
    audit_ns=clock()-t
    t=clock()
    verdict=check_v2.verify(m,obs,proof,2)
    check_ns=clock()-t
    t=clock()
    keep,info=optimize(model,rows,sizes)
    archive_ns=clock()-t
    t=clock()
    verifier=Verifier(m,obs,2)
    witness=verifier.make(keep,info["optimal"])
    generated_ns=clock()-t
    t=clock()
    report=verifier.verify(witness,info["optimal"])
    verified_ns=clock()-t
    # Re-encode surviving OTLP for the archive independently as well. An
    # original mask maps to the indices of its intersection with the archive.
    reduced=[obs[j] for j in keep]
    partial,retained_visits=reference.worlds(m,reduced)
    positions={j:i for i,j in enumerate(keep)}
    offsets={removed:i*c for i,removed in enumerate(masks(len(keep)))}
    require(bytes(partial)==bytes(fast.worlds(model,[rows[i] for i in keep])),"archive score replay")
    w=winner(full[:c])
    flips=[[],[]]
    total=0
    for t,d in enumerate(masks(n)):
        total+=1
        scores=full[t*c:(t+1)*c]
        result=winner(scores)
        removed=sum(1<<i for i in d)
        require(verifier.reference[removed]==(result,scores),"third score implementation")
        q=offsets[tuple(positions[i] for i in d if i in positions)]
        archived=partial[q:q+c]
        require(winner(archived)==result and (not scores[result] or archived[result]),
                "changed label or lost positive support")
        if result!=w:
            flips[len(d)-1].append(list(d))
    require(total==count(n)==report["masks"],"mask coverage")
    depth=1 if flips[0] else 2 if flips[1] else 3
    require(proof["status"]==("stable" if depth==3 else "flip") and
            proof["certified_through"]==depth-1,"proof depth")
    if depth<=2:
        require(sorted(ids.index(tid) for tid in proof["deleted"]) in flips[depth-1],"minimum witness")
    # Evaluate the same auditor beyond the separately checked mask budget.
    deep=audit(model,obs,4)
    deep_check=check_v2.verify(m,obs,deep,4)
    return dict(proof=proof,proof4=deep,checked_by=verdict["check"],checked4_by=deep_check["check"],
                singles=flips[0],pairs=flips[1],worlds=total,fresh_survivors=visits,
                full_sha256=digest_scores(full),retained_sha256=digest_scores(partial),
                retained_survivors=retained_visits,retained_worlds=count(len(keep)),
                receipt=witness,optimization=info,
                time_ns=dict(raw_replay=fresh_ns,audit=audit_ns,check=check_ns,archive=archive_ns,
                             make_receipt=generated_ns,verify_receipt=verified_ns))


def metadata(split,model):
    return dict(model=model.fingerprint,freeze=sha(DATA/"freeze.json") if split=="test" else None,
                telemetry=read(DATA/(split+".capture.json"))["raw_sha256"],runner=sha(__file__))


def run(split,out,start,step,maximum):
    require(0<=start<step,"invalid shard")
    model=Model.read(WEIGHTS)
    m=read(WEIGHTS)
    engine,ref=Kernel(),Reference()
    stamp=metadata(split,model)
    folder=out/"checks"
    folder.mkdir(parents=True,exist_ok=True)
    counts=Counter()
    for i,(key,obs) in enumerate(stream(DATA,split)):
        if maximum and i>=maximum:
            break
        if i%step!=start:
            continue
        require(key==f"{split}-{i:04d}" and len(obs)==48,"wrong window")
        path=folder/(key+".json")
        if path.exists():
            item=read(path)
            require(item["id"]==key and item["worlds"]==1177 and all(item[k]==v for k,v in stamp.items()),
                    "incompatible checkpoint")
            check_v2.verify(m,obs,item["proof"],2)
            Verifier(m,obs,2).verify(item["receipt"])
        else:
            item=dict(id=key,**stamp,**compare(model,m,obs,engine,ref))
            tmp=path.with_suffix(".partial")
            write(tmp,item)
            tmp.replace(path)
        counts[item["proof"]["status"]]+=1
        if sum(counts.values())%8==1:
            print(key,dict(counts),item["optimization"],flush=True)
    print("checked",sum(counts.values()),"incidents",dict(counts),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--split",choices=("dev","test"),default="test")
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--step",type=int,default=1)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--max",type=int)
    args=ap.parse_args()
    run(args.split,args.out,args.start,args.step,args.max)
