"""Exploratory audit of the model-derived filter and realistic byte denominators.

Selections are immutable. For raw policies we charge the Collector's output,
batched once per signal and window. For mixed policies we charge the actual
archive. Neither variant changes the declared JSON ceilings in the original run.
"""
import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import zlib

import check_v3
from experiments.io import labels,read,sha,write
from manyworlds.model import digest,require,wire_size
from manyworlds.v3 import Model
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.collector import screen,selection
from .configure import check_config,CFG
from .report import DEST,archived,persist
from .transcode import FOLDER_WIRE,PROTO,batches,index
from .trial import WEIGHTS,RUN,FOLDER


def gzip_size(payload):
    if not payload:
        return 0
    enc=zlib.compressobj(6,zlib.DEFLATED,31)
    body=enc.compress(payload)+enc.flush()
    require(zlib.decompress(body,31)==payload,"gzip mismatch")
    return len(body)


def costs(model,spec,obs,record,emitted,t,l,rule):
    enc=Encoder(model,obs)
    # Use the actual file-exported protobuf messages for each request.
    traces=[t[key] for key in enc.ids]
    logs=[l[key] for key in enc.ids]
    raw_sizes=list(map(wire_size,obs))
    def prices(keep,frame=None):
        a=b"".join(traces[i] for i in keep)
        b=b"".join(logs[i] for i in keep)
        raw=len(a)+len(b)
        compressed=gzip_size(a)+gzip_size(b)
        return dict(json=len(frame) if frame else sum(raw_sizes[i] for i in keep),
                    stored=len(frame) if frame else raw,gzip=gzip_size(frame) if frame else compressed,
                    raw_proto=raw,raw_gzip=compressed)
    methods={}
    for name,entry in record.get("methods",{}).items():
        keep=entry["keep"]
        frame=enc.serialize(keep) if entry["index"] else None
        if frame:
            require(sha256(frame).hexdigest()==entry["index"],"invalid index")
        methods[name]=prices(keep,frame)
        require(methods[name]["json"]==entry["bytes"],"declared bytes")
    if not methods:
        methods["full"]=prices(list(range(48)))
    span=[i for i,x in enumerate(enc.ids) if x in emitted]
    require(span==[i for i,o in enumerate(obs) if selection(rule,o)[0]],"Collector span mismatch")
    frame,result=screen(model,obs)
    indices=[i-1 for i in result["positions"]]
    checked,keep=check_v3.read_frame(spec,obs,frame)
    require(checked==enc.rows and keep==indices,"archive cross-check")
    fresh=[check_v3.cast(spec,o) for o in obs]
    rebuilt=[check_v3.cast(spec,obs[i]) if i in keep else None for i in range(48)]
    require(fresh==rebuilt==checked,"filter changed a ballot")
    require(decode(model,frame,result["digest"])[2]==fresh,"filter frame")
    methods.update(screen=prices(keep),screen_ids=prices(keep,frame),span_only=prices(span))
    return dict(keep=keep,candidates=span,active=sum(r is not None for r in fresh),
                missed_without_join=sum(v is not None and i not in span for i,v in enumerate(fresh)),
                hash=result["digest"],incident=digest(obs),methods=methods)


def run(staging,root,dest,raw_results):
    rule=check_config()
    m=Model.read(WEIGHTS)
    spec=read(WEIGHTS)
    folder=root/"wire"
    folder.mkdir(exist_ok=True,parents=True)
    rows=archived(raw_results,"retention") if raw_results else None
    for first,batch,obs in batches():
        p=staging/(first+".json")
        manifest=read(p)
        stamp=manifest["stamp"]
        selected=staging/(first+".selected.json")
        require(stamp["raw"]==sha(FOLDER/"test.jsonl.gz") and stamp["proto"]==sha(PROTO)
                and stamp["config"]==sha(CFG) and sha(selected)==manifest["selection"],"capture binding")
        emitted=set(read(selected)["selected_ids"])
        require(all(sha(staging/first/(k+".pb"))==manifest["frames"][k] for k in ("traces","logs")),"wire binding")
        traces,logs=[index(staging/first,k,obs) for k in ("traces","logs")]
        require(emitted<=set(traces) and set(traces)==set(logs),"unknown or incomplete records")
        for key,window in batch:
            z=next(rows) if rows else read(root/"retention"/(key+".json"))
            require(key==z["id"],"retention order")
            path=folder/(key+".json")
            tag=dict(id=key,stamp=stamp,transcode=manifest["frames"],retention=digest(z),code=sha(__file__),
                     adapter=sha("manyworlds/v3/collector.py"),gzip=zlib.ZLIB_RUNTIME_VERSION)
            if path.exists():
                old=read(path)
                require(all(old[k]==v for k,v in tag.items()),"stale wire record")
                continue
            out=costs(m,spec,window,z,emitted,traces,logs,rule)
            part=path.with_suffix(".partial")
            write(part,dict(tag,**out))
            part.replace(path)
        print(first,"through",key,flush=True)
    persist(root,dest,"wire")
    report=summary(dest,raw_results or dest)
    write(dest/"wire.json",report)
    with (dest/"wire.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["policy",*report["policies"]["full"]],lineterminator="\n")
        writer.writeheader()
        for k,v in report["policies"].items():
            writer.writerow(dict(policy=k,**v))
    print(report["screen"],flush=True)


def summary(dest,original):
    y=labels(FOLDER,"test")
    all_rows=[]
    cases=[]
    stamps=set()
    for w,r,d in zip(archived(dest,"wire"),archived(original,"retention"),archived(original,"diagnosis"),strict=True):
        key=w["id"]
        require(w["retention"]==digest(r) and w["incident"]==d["result"]["proof"]["incident"]
                and w["adapter"]==sha("manyworlds/v3/collector.py") and w["code"]==sha(__file__),"wire binding")
        require(set(w["candidates"])<=set(w["keep"]) and w["active"]==d["result"]["active"],"filter summary")
        stamps.add(digest(w["stamp"]))
        if y[key]["service"]:
            require(set(w["methods"])==set(r["methods"])|{"screen","screen_ids","span_only"},"policy coverage")
            cases.append((w,r))
        all_rows.append(w)
    require(len(cases)==768 and len(all_rows)==960 and len(stamps)==1,"cohort size")
    tally={}
    for k in cases[0][0]["methods"]:
        v=[a["methods"][k] for a,r in cases]
        tally[k]={field:sum(d[field] for d in v) for field in v[0]}
        for field in ("json","stored","gzip"):
            total=sum(a["methods"]["full"][field] for a,r in cases)
            tally[k][field+"_pct"]=round(100*tally[k][field]/total,5)
        if k.endswith(("_10","_20")):
            rate=Fraction(int(k.split("_")[-1]),100)
            tally[k]["exceed"]=sum(a["methods"][k]["gzip"]>rate*a["methods"]["full"]["gzip"] for a,r in cases)
        else:
            tally[k]["exceed"]=None
    restores=sum(len(a["keep"])-len(a["candidates"]) for a in all_rows)
    hits=sum(len(set(a["keep"])&set(y[a["id"]]["injected_indices"])) for a,r in cases)
    screen=dict(windows=len(all_rows),traces=len(all_rows)*48,span_candidates=sum(len(a["candidates"]) for a in all_rows),
                log_restores=restores,active=sum(a["active"] for a in all_rows),
                positive_without_span=sum(a["missed_without_join"] for a in all_rows),
                keep=sum(len(a["keep"]) for a in all_rows),incident_keep=sum(len(a["keep"]) for a,r in cases),
                injected_kept=hits,injected_total=sum(len(y[a["id"]]["injected_indices"]) for a,r in cases))
    return dict(screen=screen,policies=tally,stamp=all_rows[0]["stamp"],gzip=sorted(set(w["gzip"] for w in all_rows)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--staging",type=Path,default=FOLDER_WIRE)
    p.add_argument("--run",type=Path,default=RUN)
    p.add_argument("--dest",type=Path,default=DEST)
    p.add_argument("--original",type=Path,help="use an existing compressed result set as the source of selections")
    a=p.parse_args()
    run(a.staging,a.run,a.dest,a.original)
