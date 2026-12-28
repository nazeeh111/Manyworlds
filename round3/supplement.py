"""Continue the original study with separate receipts for work-limit cases.

Neither the committed code nor the default work limit is modified. The first
checker is attempted on every execution. Keep its unresolved result and run
a second, independently implemented count in all cases.
"""
import argparse
from pathlib import Path
from time import thread_time_ns as clock

import check_v3
import check_counts
from experiments.challenge import digest_scores
from experiments.io import read,sha,write
from experiments.native import masks
from manyworlds.model import digest,require,wire_size
from manyworlds.v3 import audit,label,spectrum
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.gate import decisions,vector
from .trial import ARMS,RUN,Challenge,stamp,stream,summary


def extra(engine,obs):
    model=engine.model
    ids,rows=model.encode(obs)
    t=clock()
    front,back,visits=engine.oracle.worlds(engine.spec,obs)
    elapsed=clock()-t
    require(engine.batch.worlds(rows)==front[:],"raw forward scores")
    t=clock()
    dist=spectrum(model,rows)
    dt=clock()-t
    counts=dist["counts"]
    data=summary(model,rows,counts)
    proof=audit(model,obs,2)
    source=Encoder(model,obs)
    t=clock()
    frame,info=source.build()
    serialize=clock()-t
    receipt=check_v3.verify_archive(engine.spec,obs,frame,len(frame))
    original,keys,recovered,stored=decode(model,frame,receipt["sha256"])
    require(not stored and original==digest(obs) and ids==keys and recovered==rows,"index identity")
    require(engine.batch.worlds(recovered)==front[:],"archive scores")
    flips=[[],[]]
    c=len(model.services)
    w=label(data["scores"])
    boundary={k:[0]*(c+1) for k in (0,1,2,46,47,48)}
    for i,d in enumerate(masks(len(rows))):
        kept=model.scores([recovered[j] for j in d])
        f=label(front[i*c:i*c+c])
        b=label(kept)
        require(kept==back[i*c:i*c+c],"raw reverse scores")
        boundary[len(d)][f if f is not None else c]+=1
        boundary[len(rows)-len(d)][b if b is not None else c]+=1
        if d and f!=w:
            flips[len(d)-1].append(list(d))
    for k,col in boundary.items():
        require(col==[r[k] for r in counts],"boundary counts")
    if proof["status"]=="flip":
        mask=sorted(ids.index(x) for x in proof["deleted"])
        require(mask in flips[len(mask)-1],"raw flip")
    x=vector(rows,data["scores"],counts)
    work=sum(1<<sum(1 for v in rows if v and v[0]==j) for j in range(c))
    require(work>2**21,"unexpected fallback")
    return dict(**data,proof=proof,counts=counts,work=dist["work"],local=work,singles=flips[0],pairs=flips[1],
                gate=decisions(model,engine.gate,x),features=x,input_bytes=sum(map(wire_size,obs)),
                index_bytes=len(frame),index_hash=receipt["sha256"],forward=digest_scores(front),
                reverse=digest_scores(back),visits=visits,
                cpu_ns=dict(fresh=elapsed,count=dt,check=None,serialize=serialize))


def replay(engine,obs):
    try:
        outcome=engine.replay(obs)
        status="verified"
    except ValueError as error:
        if str(error)!="unresolved: local enumeration limit":
            raise
        status="unresolved"
        outcome=extra(engine,obs)
    t=clock()
    check=check_counts.verify(engine.spec,obs,outcome["proof"],2)
    took=clock()-t
    require(check["counts"]==outcome["counts"] and check["distances"]==outcome["distances"],"prefix check")
    require((status=="unresolved")==(outcome["local"]>2**21),"work decision")
    require(outcome["stable"]==(outcome["proof"]["status"]=="stable"),"proof binding")
    return dict(outcome,frozen_check=status,prefix_check="verified",prefixes=check["prefixes"],prefix_ns=took)


def marker(split):
    return dict(stamp(split),supplement=sha(__file__),prefix_checker=sha("check_counts.py"))


def run(split,out,start,step,limit):
    if split=="test":
        from .freeze import verify
        verify()
    require(0<=start<step,"invalid shard")
    root=out/"extended"
    root.mkdir(parents=True,exist_ok=True)
    engine=Challenge()
    binding=marker(split)
    for i,record in enumerate(stream(split)):
        if limit is not None and i>=limit:
            break
        if i%step!=start:
            continue
        key=record["id"]
        path=root/(key+".json")
        if path.exists():
            prev=read(path)
            require(prev["stamp"]==binding and prev["id"]==key,"stale verification receipt")
            continue
        arms={a:replay(engine,record["arms"][a]) for a in ARMS}
        models=engine.comparisons(record["arms"]["incident"])
        evidence=dict(id=key,stamp=binding,arms=arms,models=models)
        part=path.with_suffix(".partial")
        write(part,evidence)
        part.replace(path)
        if (i-start)%(8*step)==0:
            print(key,[r["frozen_check"] for r in arms.values()],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=("cal","test"),default="test")
    p.add_argument("--out",type=Path,default=RUN)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    p.add_argument("--max",type=int)
    a=p.parse_args()
    run(a.split,a.out,a.start,a.step,a.max)
