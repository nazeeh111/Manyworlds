"""Reconstruct de-identified per-trace timing and log counts from pinned CSVs.

Download is explicit, the raw files stay outside the release. We never use
pod IDs, operation strings, log text, request IDs or absolute times as model
inputs. Only the declared time window, topology, elapsed time and log events
participate. The primary evaluation is the separate, prospective Relay trial.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

from experiments.io import read, sha

LOCK=Path("v2/data/nezha.lock.json")
DAYS={"early":("2022-08-22","2023-01-29"),"later":("2022-08-23","2023-01-30")}
DEFAULT=Path(".work/nezha")
LEVEL=re.compile(r'(?:"(?:level|severity)"\s*:\s*"|^\d+:\d+:\d+\.\d+\s+)(warn(?:ing)?|error|fatal|panic)\b',re.I)


def obtain(root,download,day):
    lock=read(LOCK)
    def check_file(item):
        name,digest=item
        path=root/name
        if not path.exists() and download:
            temp=path.with_suffix(".partial")
            path.parent.mkdir(parents=True,exist_ok=True)
            url="https://raw.githubusercontent.com/"+lock["repo"]+"/"+lock["commit"]+"/"+name
            subprocess.run(["curl","--fail","--silent","--show-error","--location","--max-time","180",
                            "--retry","3",url,"--output",str(temp)],check=True)
            if sha(temp)!=digest:
                raise ValueError("download mismatch "+name)
            temp.rename(path)
        if sha(path)!=digest:
            raise ValueError("source drift "+name)
        return path
    selected=[(name,h) for name,h in lock["files"].items() if name.startswith("rca_data/"+day+"/")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(check_file,selected))


class Lines:
    """Byte-accurate CSV record sizes, including embedded newlines."""
    def __init__(self,f):
        self.size=0
        self.stream=f

    def __iter__(self):
        for line in self.stream:
            self.size+=len(line)
            yield line.decode("utf-8")


def csv_rows(path,header):
    csv.field_size_limit(4*1024*1024)
    with path.open("rb") as f:
        lines=Lines(f)
        reader=csv.reader(lines)
        if next(reader)!=header.split(","):
            raise ValueError("unexpected CSV schema "+str(path))
        start=lines.size
        for row in reader:
            if row:
                yield row,lines.size-start
            start=lines.size


def events(spans,logs):
    """Inclusive, local and inbound RPC time and structural summaries."""
    children=defaultdict(list)
    for sid,(parent,*_) in spans.items():
        children[parent].append(sid)
    result=[]
    for sid,(parent,owner,operation,a,b) in spans.items():
        intervals=[]
        for child in children[sid]:
            _,_,_,x,y=spans[child]
            intervals.append((max(a,x),min(b,y)))
        local=b-a
        end=a
        for x,y in sorted(intervals):
            local-=max(0,y-max(x,end))
            end=max(y,end)
        # For a single cross-service RPC, charge residual client time
        # to the incoming edge of the server. This is a heuristic feature,
        # not an assertion of a synchronized clock or a physical cause.
        incoming=-1
        if parent in spans:
            _,origin,_,x,y=spans[parent]
            if origin!=owner and len(children[parent])==1:
                incoming=max(0,(y-x)-(b-a))
        if len(children[sid])==1 and spans[children[sid][0]][1]!=owner:
            local=0
        count,level=logs.get(sid,(0,0))
        result.append((owner,operation,b-a,local,incoming,len(children[sid]),count,level))
    return result


def sample(files,label):
    when=dt.datetime.fromisoformat(label["inject_time"]).replace(tzinfo=dt.timezone.utc)
    start=int(when.timestamp())*10**9
    if when.strftime("%H_%M")!=files[0].name[:5]:
        raise ValueError("unmatched injection window")
    if [p.name[:5] for p in files[:3]]!=[p.name[:5] for p in files[3:]]:
        raise ValueError("unmatched trace/log files")
    counts=Counter()
    size=Counter()
    traces=defaultdict(dict)
    logs=defaultdict(dict)
    bad=set()
    for path in files[:3]:
        for rec,cost in csv_rows(path,"TraceID,SpanID,ParentID,PodName,OperationName,StartTimeUnixNano,EndTimeUnixNano,Duration"):
            tid,sid,parent,pod,op,a,b,_=rec
            counts["spans"]+=1
            a,b=int(a),int(b)
            if sid in traces[tid] or a>b:
                bad.add(tid)
            traces[tid][sid]=(parent,pod.rsplit("-",2)[0],op,a,b)
            size[tid]+=cost
    for path in files[3:]:
        for rec,cost in csv_rows(path,"Timestamp,TimeUnixNano,Node,PodName,Container,TraceID,SpanID,Log"):
            counts["logs"]+=1
            if len(rec)<7:
                counts["unlinked"]+=1
                continue
            _,_,_,pod,_,tid,sid=rec[:7]
            span=traces.get(tid,{}).get(sid)
            if span is None or span[1]!=pod.rsplit("-",2)[0]:
                counts["unlinked"]+=1
                continue
            counts["linked"]+=1
            size[tid]+=cost
            n,level=logs[tid].get(sid,(0,0))
            # Some upstream rows have broken quoting in the last CSV
            # field. Retain a linked log's bytes, never guess its level.
            try:
                body=json.loads(rec[7])["log"] if len(rec)==8 else None
            except (KeyError,TypeError,ValueError):
                body=None
            if not isinstance(body,str):
                counts["undecodable_log_bodies"]+=1
                body=""
            match=LEVEL.search(body.lstrip())
            if match:
                level=max(level,1 if match[1].lower().startswith("warn") else 2)
            logs[tid][sid]=(n+1,level)
    samples=[]
    for tid,spans in traces.items():
        counts["traces"]+=1
        roots=[val for val in spans.values() if val[0]=="root"]
        if tid in bad or len(roots)!=1 or any(row[0]!="root" and row[0] not in spans for row in spans.values()):
            counts["malformed"]+=1
            continue
        offset=roots[0][3]-start
        if all(v[4]<start for v in spans.values()):
            part="before"
        elif 5*10**9<=offset<65*10**9:
            part="during"
        else:
            counts["outside"]+=1
            continue
        counts[part]+=1
        samples.append([part,hashlib.sha256(tid.encode()).hexdigest()[:32],size[tid],events(spans,logs[tid])])
    if counts["traces"]!=counts["before"]+counts["during"]+counts["outside"]+counts["malformed"]:
        raise AssertionError("trace reconciliation")
    return dict(stats=dict(counts),samples=samples,truth=label["inject_pod"].rsplit("-",2)[0],
                kind=label["inject_type"],clock_offset_s=int(when.timestamp())-int(label["inject_timestamp"]))


def extract(day,root,out,download):
    paths=obtain(root,download,day)
    faults=read(next(p for p in paths if p.suffix==".json"))
    metadata=sorted((e for v in faults.values() for e in v),key=lambda e:e["inject_time"])
    traces=sorted(p for p in paths if p.parent.name=="trace")
    logs=sorted(p for p in paths if p.parent.name=="log")
    if len(traces)!=len(logs) or len(traces)!=3*len(metadata):
        raise ValueError("unpaired case")
    out.mkdir(exist_ok=True,parents=True)
    source=sha(__file__)
    for j,label in enumerate(metadata):
        key=day+"-"+f"{j+1:02d}"
        file=out/(key+".json.gz")
        if file.exists():
            with gzip.open(file,"rt") as f:
                old=json.load(f)
            if old["source"]!=source or old["lock"]!=sha(LOCK) or old["id"]!=key:
                raise ValueError("stale reconstruction, use --out with a new directory")
            continue
        case=sample(traces[3*j:3*j+3]+logs[3*j:3*j+3],label)
        case.update(source=source,lock=sha(LOCK),id=key)
        part=file.with_suffix(".partial")
        with gzip.open(part,"wt",compresslevel=2) as f:
            json.dump(case,f,separators=(",",":"))
        part.rename(file)
        print(key,case["stats"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("split",choices=DAYS)
    ap.add_argument("--download",action="store_true")
    ap.add_argument("--root",type=Path,default=DEFAULT)
    ap.add_argument("--out",type=Path,default=Path(".work/nezha-windows"))
    ap.add_argument("--application",choices=("both","shop","rail"),default="both")
    args=ap.parse_args()
    for app,day in zip(("shop","rail"),DAYS[args.split]):
        if args.application in ("both",app):
            extract(day,args.root,args.out,args.download)
