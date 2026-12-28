"""Frozen replication on fresh workloads, including no-target controls."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import thread_time_ns as cpu,perf_counter_ns as wall

import check_counts
import check_v3
from experiments.challenge import digest_scores
from experiments.io import labels,read,sha,stream,write
from experiments.native import masks
from experiments.policies import priority_tail
from experiments.unisage import LOCK,UniSage
from manyworlds.model import digest,parse,require,wire_size
from manyworlds.retention import pack,static_keep
from manyworlds.v2.archive import optimize,capped
from manyworlds.v2.model import Model as Prior
from manyworlds.v2.audit import solve
from manyworlds.v3 import Model,label,paths,audit,spectrum
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.gate import vector,decisions
from round2.collector import RULE
from round3.calibrate import WEIGHTS as ORIGINAL
from round3.native import Batch,Dual,dense
from round3.retention import matrix,differences,predict
from round3.timing import Clock
from round3.trial import summary,name
from .acquire import FOLDER,ROOT

WEIGHTS=ROOT/"weights/deployed.json"
GATE=ROOT/"weights/gate.json"
BANK=ROOT/"weights/candidates.json.gz"
OLDER=Path("v2/weights/joint.json")
RUN=Path(".work/paired-run")


def configurations():
    with gzip.open(BANK,"rt") as f:
        data=json.load(f)
    return {k:Model.from_dict(v["spec"]) for k,v in data.items()}


def ranked(rows,models):
    alternatives={}
    for key,m in models.items():
        order=[m.route(items) for items in rows[key.split("-")[0]]]
        t=cpu()
        stat=spectrum(m,order)
        dt=cpu()-t
        p=predict(m,order)
        alternatives[key]=dict(p,count_ns=dt,active=sum(bool(v) for v in order),work=stat["work"])
    return alternatives


def outcomes(spec,m,gate,obs,ref,batch):
    ids,rows=m.encode(obs)
    n=len(rows)
    v=len(m.services)
    start=cpu()
    hist=spectrum(m,rows)
    elapsed=cpu()-start
    base=summary(m,rows,hist["counts"])
    cert=audit(m,obs,2)
    t=cpu()
    checked=check_counts.verify(spec,obs,cert,2)
    dt=cpu()-t
    require(checked["counts"]==hist["counts"] and checked["distances"]==base["distances"],"histogram")
    a,b,visits=ref.worlds(spec,obs)
    require(n==48 and a[:]==batch.worlds(rows),"forward scores")
    source=Encoder(m,obs)
    frame,meta=source.build()
    report=check_v3.verify_archive(spec,obs,frame,len(frame))
    binding,keys,other,raw=decode(m,frame,report["sha256"])
    require(keys==ids and other==rows and not raw and binding==digest(obs),"round trip")
    w=label(base["scores"])
    changes=[[],[]]
    hist_check=Counter()
    for j,d in enumerate(masks(n)):
        active=a[j*v:j*v+v]
        small=b[j*v:j*v+v]
        require(m.scores([other[i] for i in d])==small,"reverse scores")
        f=label(active)
        z=label(small)
        if d and f!=w:
            changes[len(d)-1].append(list(d))
        hist_check[len(d),f]+=1
        hist_check[n-len(d),z]+=1
    for j in (0,1,2,46,47,48):
        require([hist_check[j,c] for c in [*range(v),None]]==[r[j] for r in hist["counts"]],"direct mass")
    if cert["status"]=="flip":
        cut=sorted(ids.index(tid) for tid in cert["deleted"])
        require(cut in changes[len(cut)-1],"witness")
    x=vector(rows,base["scores"],hist["counts"])
    return dict(base,proof=cert,counts=hist["counts"],singles=changes[0],pairs=changes[1],
                gate=decisions(m,gate,x),features=x,index_bytes=len(frame),index_hash=meta["digest"],
                count_ns=elapsed,check_ns=dt,prefixes=checked["prefixes"],input_bytes=sum(map(wire_size,obs)),
                forward=digest_scores(a),reverse=digest_scores(b),visits=visits)


def policies(m,spec,obs,order,bench,seed,rule):
    batch=bench.batch
    t=cpu()
    costs=list(map(wire_size,obs))
    sizing=cpu()-t
    total=sum(costs)
    t=cpu()
    source=Encoder(m,obs)
    fixed=cpu()-t
    baseline=matrix(batch,source.rows)
    result={}
    ids=source.ids

    def capture(key,keep,selection,limit=None,frame=None,optimal=None):
        raw_bytes=sum(costs[i] for i in keep)
        charge=len(frame) if frame else raw_bytes
        require((limit is None or charge<=limit) and keep==sorted(set(keep)),"selection")
        view=[row if j in keep else None for j,row in enumerate(source.rows)]
        changes=differences(baseline,matrix(batch,view))
        if frame:
            stamp,actual,recovered,raw=decode(m,frame)
            require(stamp==digest(obs) and actual==ids and sorted(raw)==keep and recovered==source.rows,"archive")
            check,chosen=check_v3.read_frame(spec,obs,frame)
            require(check==source.rows and chosen==keep,"frame verification")
        else:
            recovered=m.encode([obs[i] for i in keep])[1]
            require(recovered==[source.rows[i] for i in keep],"raw projection")
        prediction=predict(m,recovered)
        timing=bench.compare(recovered,min(3,prediction["depth"] or 3),seed)
        result[key]=dict(prediction,bytes=charge,raw_bytes=raw_bytes,keep=keep,changes=[0]*3 if frame else changes,
                         raw_changes=changes,cap=limit,select_ns=selection,times_ns=timing,optimal=optimal,
                         index=sha256(frame).hexdigest() if frame else None)

    capture("full",list(range(len(obs))),0)
    t=cpu()
    h=[j for j,k in enumerate(ids) if int(k[-14:],16)*5<2**56]
    capture("head20",h,cpu()-t)
    t=cpu()
    chosen=[j for j,o in enumerate(obs) if static_keep(o,rule)]
    capture("collector",chosen,cpu()-t)
    t=cpu()
    tail=priority_tail([parse(x) for x in obs])
    tail_cost=cpu()-t
    t=cpu()
    random_order=sorted(range(len(obs)),key=lambda j:ids[j])
    uniform_cost=cpu()-t
    t=cpu()
    vectors=dense(m.encode(obs)[1],len(m.services))
    raw=optimize(batch.model,vectors,costs)
    raw_time=cpu()-t+sizing
    capture("certified",raw[0],raw_time,optimal=raw[1]["optimal"])
    require(not any(result["certified"]["changes"]),"raw guarantee")
    t=cpu()
    frame,meta=source.build()
    capture("votes",[],fixed+cpu()-t,frame=frame)
    for percent in (10,20):
        budget=total*percent//100
        for key,ranking,duration in [("uniform",random_order,uniform_cost),("tail",tail,tail_cost),
                                     ("unisage",order["order"],order["ns"])]:
            t=cpu()
            kept=pack(ranking,costs,budget)
            capture(f"{key}_{percent}",kept,cpu()-t+duration+sizing,budget)
        t=cpu()
        kept,detail=capped(batch.model,vectors,costs,budget,2,raw)
        capture(f"raw_cap_{percent}",kept,cpu()-t+raw_time,budget)
        for key in ("pivotal","score"):
            source._values=None
            t=cpu()
            frame,meta=source.build(budget,utility=key)
            capture(f"{key}_{percent}",meta["kept"],cpu()-t+fixed,budget,frame,meta["utility_optimal"])
    return result


def run(folder,out,start,step,mode,smoke):
    if not smoke:
        from .freeze import verify
        verify()
    require(0<=start<step,"invalid shard")
    y=labels(folder,"test")
    engine=None
    spec=read(WEIGHTS)
    m=Model.from_dict(spec)
    gate=read(GATE)
    older=Prior.read(OLDER)
    prev=Model.read(ORIGINAL)
    models=configurations()
    rule=read(RULE)
    batch=Batch(m)
    reference=Dual()
    clock=Clock(batch)
    dest=out/mode
    dest.mkdir(exist_ok=True,parents=True)
    sig=dict(code=sha(__file__),model=m.fingerprint,input=read(folder/"test.capture.json")["raw_sha256"],
             candidate=sha(BANK),reference=sha(ORIGINAL),pin=LOCK["commit"])
    from manyworlds.model import features
    for i,(key,obs) in enumerate(stream(folder,"test")):
        if i%step!=start:
            continue
        path=dest/(key+".json")
        if path.exists():
            a=read(path)
            require(a["id"]==key and a["stamp"]==sig,"stale record")
            continue
        r=dict(id=key,stamp=sig)
        if mode=="diagnosis":
            x=outcomes(spec,m,gate,obs,reference,batch)
            _,old_rows=older.encode(obs)
            old=solve(older,old_rows,2)
            base=predict(prev,prev.encode(obs)[1])
            parsed=[parse(o) for o in obs]
            codes={k:[features(o,m.services,models[k+"-rule"].cuts) for o in parsed] for k in ("clock","absolute")}
            rivals=ranked(codes,models)
            rivals["first"]=base
            rivals["v2"]=dict(label=name(older,label(old["scores"])),stable=old["status"]=="stable",
                               scores=old["scores"])
            r.update(result=x,models=rivals)
        elif mode=="retention":
            if y[key]["service"] is None:
                r.update(control=True)
            else:
                if engine is None:
                    st=wall()
                    engine=UniSage(next(legacy_training())[1])
                    setup=wall()-st
                t=cpu()
                rank,detail=engine.order(obs)
                duration=cpu()-t
                require(sorted(rank)==list(range(48)),"sampling order")
                upstream=dict(order=rank,detail=detail,ns=duration,setup_wall_ns=setup)
                methods=policies(m,spec,obs,upstream,clock,80179+i,rule)
                indices=set(y[key]["injected_indices"])
                for z in methods.values():
                    z["injected_kept"]=len(indices.intersection(z["keep"]))
                r.update(control=False,sage=upstream,methods=methods)
        part=path.with_suffix(".partial")
        write(part,r)
        part.replace(path)
        if (i-start)%(12*step)==0:
            print(mode,key,flush=True)


def legacy_training():
    return stream("data","train")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("diagnosis","retention"))
    p.add_argument("--out",type=Path,default=RUN)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    p.add_argument("--smoke",type=Path)
    a=p.parse_args()
    if a.smoke and (a.smoke.resolve()==FOLDER.resolve() or a.out.resolve()==RUN.resolve()):
        p.error("use separate smoke inputs and outputs")
    run(a.smoke or FOLDER,a.out,a.start,a.step,a.mode,bool(a.smoke))
