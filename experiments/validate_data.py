"""Check chronology, unit uniqueness, structural integrity and injected routes."""
from collections import Counter
from pathlib import Path
import hashlib
import re

from .capture import COUNTS, SERVICES
from .freeze import verify
from .io import labels,read,sha,stream,write
from manyworlds.model import parse,records,wire_size

OPERATIONS={"reserve","estimate","browse","confirm","return","express","serve"}
MESSAGES={"retry completed","operation failed","request complete","request unavailable"}


def validate():
    verify()
    seen=set()
    previous=0
    figures={}
    for split in ["train","dev","test"]:
        manifest=read(f"data/{split}.capture.json")
        gt=labels("data",split)
        distinct=set()
        spans=logs=size=traces=0
        counts=Counter()
        modes=Counter()
        window=[]
        for key,obs in stream("data",split):
            if key=="reference":
                if split!="train" or len(obs)!=384:
                    raise ValueError("reference split")
                continue
            if len(obs)!=48 or key in distinct or key!=f"{split}-{len(distinct):04d}":
                raise ValueError("incident frame")
            distinct.add(key)
            truth=gt[key]
            targets=set(truth["injected_indices"])
            if len(targets)<2 or len(targets)!=len(truth["injected_indices"]) or not targets<=set(range(48)):
                raise ValueError("invalid interventions")
            name=truth["service"]
            group="shift" if truth["shift"] else "ordinary"
            counts[group+"."+name]+=1
            modes[group+"."+truth["type"]]+=1
            for i,o in enumerate(obs):
                tid,items,events=parse(o)
                if tid in seen:
                    raise ValueError("trace ID reuse")
                seen.add(tid)
                traces+=1
                spans+=len(items)
                logs+=len(events)
                size+=wire_size(o)
                if i in targets and not any(s==name for s,d,e in items):
                    raise ValueError("injected service was not called")
                start=end=0
                for s,r in records(o["traces"],"traces"):
                    if s not in SERVICES+("gateway",) or r["name"] not in OPERATIONS:
                        raise ValueError("unexpected metadata")
                    if s=="gateway":
                        start,end=int(r["startTimeUnixNano"]),int(r["endTimeUnixNano"])
                if not manifest["start_ns"]<=start<=end<=manifest["end_ns"] or start<previous:
                    raise ValueError("window order or clock drift")
                previous=end
                window.append(start)
                for s,r in records(o["logs"],"logs"):
                    if r["body"]["stringValue"] not in MESSAGES:
                        raise ValueError("log outside vocabulary")
        if distinct!=set(gt) or len(gt)!=COUNTS[split]:
            raise ValueError("incomplete labels")
        if len(set(counts.values()))!=1 or len(set(modes.values()))!=1:
            raise ValueError("unexpected class balance")
        figures[split]=dict(incidents=len(gt),traces=traces,spans=spans,logs=logs,bytes=size,
                            first=window[0],last=window[-1],counts=dict(counts),modes=dict(modes),
                            manifest=sha(f"data/{split}.capture.json"))
        print(split,traces,size,flush=True)
    ref=next(stream("data","train"))[1]
    ref_ids={parse(o)[0] for o in ref}
    if ref_ids&seen or len(ref_ids)!=384:
        raise ValueError("reference reuse")
    write("results/data.json",{"splits":figures,"nonincident_reference":len(ref_ids),
                               "unique_traces":len(seen|ref_ids),"reused_ids":0})


if __name__=="__main__":
    validate()
