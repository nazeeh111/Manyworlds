"""Extract a real, self-contained deletion and archive example from a held-out record."""
import argparse
import csv
from pathlib import Path

import check_counts
import check_v3
from experiments.io import read,write,labels,stream as single
from experiments.native import masks
from manyworlds.model import digest,require,wire_size
from manyworlds.otlp import assemble,requests,write_requests
from manyworlds.v3 import Model,label,paths,spectrum,audit
from manyworlds.v3.archive import Encoder,decode,importance
from manyworlds.v3.outages import diagram,group_paths,distribution
from manyworlds.v3.reverse import reverse_pivotal
from paired.outages import blocks
from .capture import stream,DATA
from .calibrate import WEIGHTS


def case(profile,key,dest):
    paired=profile=="paired"
    model_path=Path("v3/paired/weights/deployed.json") if paired else WEIGHTS
    folder=Path("v3/paired/data") if paired else DATA
    y=labels(folder,"test")[key]
    if paired:
        obs=next(x for k,x in single(folder,"test") if k==key)
        arms={}
    else:
        row=next(x for x in stream("test") if x["id"]==key)
        obs=row["arms"]["incident"]
        arms={k:v for k,v in row["arms"].items() if k!="incident"}
    model=Model.read(model_path)
    spec=read(model_path)
    ids,rows=model.encode(obs)
    cert=audit(model,obs,2)
    counts=spectrum(model,rows)
    counts.update(services=[*model.services,None],source=digest(obs),model=model.fingerprint,worlds=1<<len(obs))
    check=check_counts.verify(spec,obs,cert,2)
    require(check["counts"]==counts["counts"],"counter mismatch")
    base,targets=paths(model,rows)
    groups=dict(incident=digest(obs),groups=blocks(obs))
    groups["order"]=list(groups["groups"])
    g=diagram(model,rows,groups["groups"])
    outcomes=dict(paths=group_paths(g),counts=distribution(g),nodes=len(g["nodes"]),work=g["work"])
    source=Encoder(model,obs)
    total=sum(map(wire_size,obs))
    votes,small=source.build()
    influence=reverse_pivotal(model,rows)
    source._values=importance(influence)
    frame,larger=source.build(total//5)
    require(check_v3.verify_archive(spec,obs,votes,len(votes))["valid"] and
            check_v3.verify_archive(spec,obs,frame,total//5)["valid"],"archive proof")
    require(decode(model,frame,larger["digest"])[2]==rows,"archive mismatch")
    dest.mkdir(parents=True,exist_ok=False)
    write_requests(obs,dest/"otlp")
    require(obs==assemble(requests(dest/"otlp/traces.jsonl"),requests(dest/"otlp/logs.jsonl")),"OTLP round trip")
    for name,obj in (("incident",obs),("proof",cert),("counts",counts),("groups",groups),
                     ("outages",outcomes),("assignment",y)):
        write(dest/(name+".json"),obj)
    (dest/"index.mw").write_bytes(votes)
    (dest/"retained.mw").write_bytes(frame)
    witness=[ids.index(s) for s in cert["deleted"]]
    flips=[[],[]]
    catalog=[]
    with (dest/"scores.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["first","second",*model.services,"diagnosis"])
        for d in masks(len(rows)):
            r=model.scores([x for j,x in enumerate(rows) if j not in d])
            who=label(r)
            if label(base)!=who:
                flips[len(d)-1].append([v+1 for v in d])
            w.writerow([*(list(v+1 for v in d)+[""]*(2-len(d))),*r,model.services[who] if who is not None else "unsupported"])
            if set(d)<=set(witness):
                catalog.append(dict(drop=[v+1 for v in d],scores=r,label=model.services[who] if who is not None else None))
    paired_effects={}
    for mode,arm in arms.items():
        result=audit(model,arm)
        paired_effects[mode]=dict(label=result["diagnosis"],scores=result["scores"],status=result["status"])
        write(dest/(mode+".json"),arm)
    details=dict(id=key,profile=profile,weights=str(model_path),truth=y["service"],observations=len(obs),
                 input_bytes=total,index=small,archive=larger,worlds=1<<len(obs),scores=catalog,
                 targets=[dict(service=s,distance=check["distances"][j if j is not None else -1],
                               remove=[i+1 for i in targets[j]] if j in targets else None)
                          for j,s in [*enumerate(model.services),(None,None)]],
                 reversing_singles=len(flips[0]),reversing_pairs=len(flips[1]),
                 interventions=paired_effects,trigger=[i+1 for i in witness])
    write(dest/"case.json",details)
    with (dest/"influence.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["trace","bytes","owner","channel","vote","pivotal_orders","retained","injected"])
        for j,r in enumerate(rows):
            s,h,v=r if r else (None,None,0)
            w.writerow([j+1,wire_size(obs[j]),model.services[s] if s is not None else "",
                        spec["channels"][h] if h is not None else "",v,source._values[j],int(j in larger["kept"]),
                        int(j in y["injected_indices"])])
    print(key,cert["diagnosis"],details["trigger"],cert.get("after"),total,len(votes),len(frame))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("profile",choices=("first","paired"))
    p.add_argument("key")
    p.add_argument("dest",type=Path)
    a=p.parse_args()
    case(a.profile,a.key,a.dest)
