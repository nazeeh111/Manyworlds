"""Run the primary mathematical challenge on all three executions of each plan."""
import argparse
from collections import Counter
import gzip
import json
from math import comb
from pathlib import Path
from time import thread_time_ns as clock

import check_v3
from experiments.challenge import digest_scores
from experiments.io import read,sha,write
from experiments.native import masks
from manyworlds.model import require,digest,wire_size
from manyworlds.v2.model import Model as V2
from manyworlds.v3 import Model,audit,paths,spectrum,label
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.count import condition
from manyworlds.v3.gate import decisions,vector
from .capture import DATA,ARMS,stream
from .calibrate import WEIGHTS,GATE
from .native import Dual,Batch

RUN=Path(".work/run3")
DEST=Path("v3/results")
OTHER=Path("v2/weights/joint.json")
CONTROL=Path("v3/weights/residuals.json.gz")
SIZE=48
WORLDS=1<<SIZE
NATIVE=1+SIZE*(SIZE+1)//2


def name(model,i):
    return model.services[i] if i is not None else None


def summary(model,rows,counts):
    base,ways=paths(model,rows)
    names=[*model.services,None]
    w=label(base)
    dists=[next((i for i,n in enumerate(row) if n),None) for row in counts]
    require(len(dists)==len(names) and sum(map(sum,counts))==1<<len(rows),"world coverage")
    for c,d in enumerate(dists):
        t=None if c==len(model.services) else c
        if d is None:
            require(t not in ways,"unreachable target")
        else:
            require(len(ways[t])==d,"target distance")
            rest=[row for i,row in enumerate(rows) if i not in ways[t]]
            require(label(model.scores(rest))==t,"wrong target witness")
    first=min((d for d in dists if d),default=None)
    stability=bool(w is not None and first is not None and first>2)
    return dict(label=name(model,w),scores=base,distances=dists,depth=first,stable=stability,
                active=sum(bool(r) for r in rows),targets=[ways.get(c) for c in [*range(len(model.services)),None]])


class Challenge:
    def __init__(self):
        self.spec=read(WEIGHTS)
        self.model=Model.from_dict(self.spec)
        self.gate=read(GATE)
        self.oracle=Dual()
        self.batch=Batch(self.model)
        self.v2=V2.read(OTHER)
        with gzip.open(CONTROL,"rt") as f:
            records=json.load(f)
        self.controls={k:Model.from_dict(v["spec"]) for k,v in records.items() if k!="conversion"}
        self.controls["scratch"]=Model.read("v3/weights/model.json")

    def replay(self,obs):
        model=self.model
        ids,rows=model.encode(obs)
        n=len(rows)
        c=len(model.services)
        require(n==SIZE,"wrong row size")
        t=clock()
        a,b,visits=self.oracle.worlds(self.spec,obs)
        fresh=clock()-t
        require(self.batch.worlds(rows)==a[:],"native forward score disagreement")
        t=clock()
        result=spectrum(model,rows)
        counted=clock()-t
        hist=result["counts"]
        data=summary(model,rows,hist)
        proof=audit(model,obs,2)
        t=clock()
        verdict=check_v3.verify(self.spec,obs,proof,2)
        checked=clock()-t
        require(verdict["counts"]==hist and verdict["distances"]==data["distances"],"independent distribution")
        require(data["stable"]==(proof["status"]=="stable"),"depth disagreement")
        changes=[[],[]]
        terminal=Counter()
        source=Encoder(model,obs)
        t=clock()
        frame,stats=source.build()
        coded=clock()-t
        require(frame is not None,"compact representation")
        receipt=check_v3.verify_archive(self.spec,obs,frame,len(frame))
        identity,keys,recovered,raw=decode(model,frame,receipt["sha256"])
        require(keys==ids and identity==digest(obs) and not raw,"record order")
        require(self.batch.worlds(recovered)==a[:],"archive deletion scores")
        w=label(data["scores"])
        for i,d in enumerate(masks(n)):
            values=a[i*c:i*c+c]
            current=label(values)
            if d and current!=w:
                changes[len(d)-1].append(list(d))
            require(model.scores([recovered[j] for j in d])==b[i*c:i*c+c],"raw survivor basis")
            terminal[len(d),current]+=1
            terminal[n-len(d),label(b[i*c:i*c+c])]+=1
        for k in (0,1,2,n-2,n-1,n):
            require([terminal[k,j] for j in [*range(c),None]]==[row[k] for row in hist],"cardinality check")
        if proof["status"]=="flip":
            mask=sorted(ids.index(x) for x in proof["deleted"])
            require(mask in changes[len(mask)-1],"witness mismatch")
        x=vector(rows,data["scores"],hist)
        return dict(**data,proof=proof,counts=hist,work=result["work"],local=verdict["local_assignments"],
                    singles=changes[0],pairs=changes[1],gate=decisions(model,self.gate,x),features=x,
                    input_bytes=sum(map(wire_size,obs)),index_bytes=len(frame),index_hash=receipt["sha256"],
                    forward=digest_scores(a),reverse=digest_scores(b),visits=visits,
                    cpu_ns=dict(fresh=fresh,count=counted,check=checked,serialize=coded))

    def comparisons(self,obs):
        m=self.v2
        _,vectors=m.encode(obs)
        vals=m.scores(vectors)
        groups=[[(j//3,j%3,v) for j,v in enumerate(r) if v] for r in vectors]
        t=clock()
        general=condition(groups,len(vals),m.rank,limit=4096)
        runtime=clock()-t
        base=label(vals)
        depth=None
        if general["status"]=="complete":
            hist=general["counts"]
            require(hist[base if base is not None else -1][0]==1,"v2 base")
            depth=next((k for k,z in enumerate(hist[base if base is not None else -1]) if z<comb(SIZE,k)),None)
        out={"v2":dict(label=name(m,base),depth=depth,active=sum(bool(t) for t in groups),
                       shared=sum(len(t)>1 for t in groups),cpu_ns=runtime,distribution=general)}
        for key,model in self.controls.items():
            _,r=model.encode(obs)
            t=clock()
            law=spectrum(model,r)
            elapsed=clock()-t
            z=summary(model,r,law["counts"])
            out[key]=dict(label=z["label"],depth=z["depth"],active=z["active"],
                          pool_states=law["work"]["pool_states"],cpu_ns=elapsed)
        return out

    def window(self,row):
        # No labels inform inference, eligibility, or archive decisions.
        return dict(id=row["id"],arms={arm:self.replay(row["arms"][arm]) for arm in ARMS},
                    models=self.comparisons(row["arms"]["incident"]))


def stamp(split):
    return dict(model=sha(WEIGHTS),gate=sha(GATE),capture=read(DATA/(split+".capture.json"))["raw_sha256"],
                runner=sha(__file__),oracle=sha("experiments/duality.cpp"),counter=sha("manyworlds/v3/count.py"),
                verification=sha("check_v3.py"),reference=sha(OTHER),controls=sha(CONTROL))


def run(split,out,start,step,limit):
    require(0<=start<step,"invalid shard")
    if split=="test":
        from .freeze import verify
        verify()
    folder=out/"checks"
    folder.mkdir(parents=True,exist_ok=True)
    expected=stamp(split)
    auditor=Challenge()
    for i,row in enumerate(stream(split)):
        if limit is not None and i>=limit:
            break
        if i%step!=start:
            continue
        key=row["id"]
        path=folder/(key+".json")
        if path.is_file():
            prev=read(path)
            require(prev["id"]==key and prev["stamp"]==expected,"stale check")
            continue
        item=auditor.window(row)
        part=path.with_suffix(".partial")
        write(part,dict(item,stamp=expected))
        part.replace(path)
        if (i-start)%(step*8)==0:
            print(key,item["arms"]["incident"]["depth"],item["arms"]["incident"]["cpu_ns"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=("cal","test"),default="test")
    p.add_argument("--out",type=Path,default=RUN)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    p.add_argument("--max",type=int)
    a=p.parse_args()
    run(a.split,a.out,a.start,a.step,a.max)
