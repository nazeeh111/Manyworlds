"""Supplementary raw-only check and timed reads for the replication.

Read every selected raw body, independently re-infer on every surviving set
through two more losses, then lift the local masks back to all 48 positions.
Archive predictions are evaluated both with and without their stored votes.
"""
import argparse
from hashlib import sha256
from pathlib import Path
from time import thread_time_ns as cpu

import check_v3
from experiments.io import read,write,sha,stream
from experiments.native import masks,count
from manyworlds.model import canonical,digest,load_json,require
from manyworlds.v3 import Model
from manyworlds.v3.archive import Encoder,decode
from round3.native import Dual
from round3.retention import predict
from .trial import FOLDER,WEIGHTS,RUN

MASKS=tuple(masks(48))


def recover(spec,raw,keep,ref):
    front,back,visits=ref.worlds(spec,raw)
    n=len(keep)
    names=spec["services"]
    size=len(names)
    require(visits==count(n)*n,"incomplete fresh reference")
    results={}
    for j,local in enumerate(masks(n)):
        cut=tuple(keep[i] for i in local)
        scores=front[j*size:(j+1)*size]
        winner=check_v3.label(scores)
        results[cut]=names[winner] if winner is not None else None
    positions=set(keep)
    lifted=[results[tuple(i for i in mask if i in positions)] for mask in MASKS]
    return lifted,front[:size]


def check(model,spec,obs,trial,ref):
    data=[(canonical(o["traces"]),canonical(o["logs"])) for o in obs]
    enc=Encoder(model,obs)
    baseline=None
    out={}
    methods=trial["methods"]
    for name in ["full",*sorted(set(methods)-{"full"})]:
        z=methods[name]
        keep=z["keep"]
        require(keep==sorted(set(keep)) and all(0<=i<48 for i in keep),"record indices")
        if z["index"]:
            frame=enc.serialize(keep)
            size=len(frame)
            require(sha256(frame).hexdigest()==z["index"],"frame content")
            t=cpu()
            source,ids,rows,stored=decode(model,frame)
            duration=cpu()-t
            require(source==digest(obs) and ids==enc.ids and rows==enc.rows and sorted(stored)==keep,
                    "archive identity")
            raw=[stored[i] for i in keep]
        else:
            payloads=[data[i] for i in keep]
            size=sum(len(x)+len(y) for x,y in payloads)
            t=cpu()
            raw=[dict(traces=load_json(x),logs=load_json(y)) for x,y in payloads]
            _,rows=model.encode(raw)
            duration=cpu()-t
        require(size==z["bytes"] and sum(len(data[i][0])+len(data[i][1]) for i in keep)==z["raw_bytes"]
                and raw==[obs[i] for i in keep],"payload accounting")
        p=predict(model,rows)
        require(all(p[k]==z[k] for k in ("depth","scores","label","stable")),"reopened answer")
        lifted,scores=recover(spec,raw,keep,ref)
        if name=="full":
            baseline=lifted
        changes=[0,0,0]
        for d,x,y in zip(MASKS,lifted,baseline,strict=True):
            changes[len(d)]+=int(x!=y)
        stable=lifted[0] is not None and all(x==lifted[0] for x in lifted)
        require(changes==z["raw_changes"],"raw deletion disagreements")
        if not z["index"]:
            require(scores==p["scores"] and lifted[0]==p["label"] and stable==p["stable"]
                    and changes==z["changes"],"fresh raw diagnosis")
        else:
            require(p["label"]==baseline[0] and not any(z["changes"]),"archive outcome")
        out[name]=dict(decode_ns=duration,verify_ns=p["verify_ns"],raw_label=lifted[0],raw_stable=stable,
                       raw_scores=scores,answer_digest=digest(lifted),masks=count(len(keep)))
    return out


def run(dest,folder,start,step,ready,archive):
    require(0<=start<step,"invalid shard")
    spec=read(WEIGHTS)
    model=Model.from_dict(spec)
    ref=Dual()
    dest.mkdir(exist_ok=True,parents=True)
    stamp=dict(code=sha(__file__),model=model.fingerprint,reference=sha("experiments/duality.cpp"))
    if archive:
        from .report import archived
        records=archived(archive,"retention")
    else:
        records=None
    for i,(key,obs) in enumerate(stream(FOLDER,"test")):
        r=next(records) if records else None
        if i%step!=start:
            continue
        path=dest/(key+".json")
        if r is None:
            src=folder/"retention"/(key+".json")
            if ready and not src.exists():
                print("reached first pending input",key,flush=True)
                break
            r=read(src)
        require(r["id"]==key,"wrong order")
        tag=dict(stamp=stamp,id=key,retention=digest(r))
        if path.exists():
            existing=read(path)
            require(all(existing[k]==v for k,v in tag.items()),"stale supplemental check")
            continue
        out={} if r["control"] else check(model,spec,obs,r,ref)
        tmp=path.with_suffix(".partial")
        write(tmp,dict(tag,methods=out))
        tmp.replace(path)
        if (i-start)%(24*step)==0:
            print(key,len(out),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=RUN/"replay")
    p.add_argument("--run",type=Path,default=RUN)
    p.add_argument("--archive",type=Path,help="read compressed retention results in this directory")
    p.add_argument("--ready",action="store_true",help="stop at first unfinished record")
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    a=p.parse_args()
    run(a.out,a.run,a.start,a.step,a.ready,a.archive)
