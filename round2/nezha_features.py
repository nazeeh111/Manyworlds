"""Make a compact trace-level transfer corpus from the Nezha CSV reconstruction.

Reference distributions use only complete traces ending before the injection
in the same three-file episode. A decision never updates this reference.
"""
import argparse
from collections import defaultdict, Counter
import gzip
import json
import math
from pathlib import Path

from experiments.io import sha
from manyworlds.model import canonical
from . import nezha_source as source


ROOT=Path("v2/data")
FIELDS=("local","edge","inclusive","short","children_down","children_up","logs_down",
        "logs_up","warning","error","edge_present","reliable","peak_ms","rare")


def up(value,baseline,pad):
    return min(80,max(0,round(8*math.log2((value+pad)/(baseline+pad)))))


def stats(before):
    samples=defaultdict(lambda:[[] for _ in range(6)])
    for events in before:
        for s,op,elapsed,local,edge,children,logs,severity in events:
            for seq,v in zip(samples[s,op],(elapsed,local,edge,children,logs,severity)):
                if v>=0:
                    seq.append(v)
    result={}
    for kind,values in samples.items():
        profile=[]
        for column in values:
            size=len(column)
            column.sort()
            profile.append((size,*[column[(size-1)*q//100] if size else 0 for q in (5,50,95,99)]))
        result[kind]=profile
    return result


def signals(profile,events,roster):
    result={}
    for service,op,elapsed,local,edge,children,logs,severity in events:
        host=roster[service]
        row=result.setdefault(host,[0]*len(FIELDS))
        base=profile.get((service,op))
        if base is None:
            row[13]=1
            row[8]=max(row[8],int(severity==1))
            row[9]=max(row[9],int(severity>=2))
            continue
        duration,self_time,inbound,fanout,count,level=base
        n=duration[0]
        # Positive excess is measured in eighth-octaves over the 95th
        # percentile. Small regularizers suppress near-zero clock noise.
        values=(up(local,self_time[3],100000),
                up(edge,inbound[3],250000) if edge>=0 and inbound[0] else 0,
                up(elapsed,duration[3],100000),
                up(duration[1],elapsed,100000),
                up(fanout[1],children,1),up(children,fanout[3],1),
                up(count[1],logs,1),up(logs,count[3],1),
                int(severity==1 and level[3]<1),int(severity>=2 and level[3]<2),
                int(edge>=0),int(n>=8),up(max(local,edge),0,1000000),int(n<3))
        for j,value in enumerate(values):
            if row[j]<value:
                row[j]=value
    return [[s,*v] for s,v in sorted(result.items())]


def features(case):
    before=[events for part,tid,cost,events in case["samples"] if part=="before"]
    during=[(tid,cost,events) for part,tid,cost,events in case["samples"] if part=="during"]
    names=sorted({event[0] for _,_,_,events in case["samples"] for event in events})
    roster={name:i for i,name in enumerate(names)}
    if not 2<=len(names)<=64:
        raise ValueError("unexpected observed service count")
    profile=stats(before)
    # The most extreme local span on a busy service can be large even
    # when healthy. Record a per-service noise floor using the BEFORE
    # observations, never the concurrent or future deletion worlds.
    normal=[[] for _ in names]
    for events in before:
        for host,*signal in signals(profile,events,roster):
            normal[host].append(signal)
    floors=[]
    for samples in normal:
        floors.append([sorted(column)[math.ceil(0.98*len(column))-1] for column in zip(*samples)]
                      if samples else [0]*len(FIELDS))
    seen=set()
    rows=[]
    prices=[]
    for tid,price,observations in sorted(during):
        if tid in seen:
            raise ValueError("duplicate during-incident trace")
        seen.add(tid)
        rows.append(signals(profile,observations,roster))
        prices.append(price)
    if len(rows)!=case["stats"].get("during",0):
        raise ValueError("missing traces")
    # Discard trace, operation and pod IDs and the original textual fields.
    return dict(id=case["id"],services=names,rows=rows,floors=floors,bytes=prices,truth=case["truth"],
                kind=case["kind"],stats=case["stats"],clock_offset_s=case["clock_offset_s"])


def make(split,folder,dest):
    result=[]
    source_sha=sha(source.__file__)
    lock=sha(source.LOCK)
    for day,expected in zip(source.DAYS[split],(24,28) if split=="early" else (32,17)):
        counts=Counter()
        ids=set()
        for i in range(1,expected+1):
            key=f"{day}-{i:02d}"
            with gzip.open(folder/(key+".json.gz"),"rt") as stream:
                case=json.load(stream)
            if case["source"]!=source_sha or case["lock"]!=lock or case["id"]!=key:
                raise ValueError("inconsistent source for "+key)
            new={s[1] for s in case["samples"]}
            if ids & new:
                raise ValueError("duplicate ID across episodes")
            ids.update(new)
            counts.update(case["stats"])
            result.append(features(case))
            if i%6==0:
                print(key,"processed",flush=True)
        print(day,dict(counts),flush=True)
    obj=dict(format="manyworlds-nezha/1",features=FIELDS,source=source_sha,extractor=sha(__file__),
             lock=lock,split=split,cases=result)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open("xb") as f,gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0) as z:
        z.write(canonical(obj))
    print(dest,sha(dest),len(result),flush=True)


def load(split,folder=ROOT):
    with gzip.open(folder/("nezha-"+split+".json.gz"),"rt") as f:
        obj=json.load(f)
    if (obj["format"]!="manyworlds-nezha/1" or tuple(obj["features"])!=FIELDS or
            obj["split"]!=split or obj["lock"]!=sha(source.LOCK) or
            obj["source"]!=sha(source.__file__) or obj["extractor"]!=sha(__file__)):
        raise ValueError("incompatible feature table")
    return obj["cases"]


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("split",choices=source.DAYS)
    ap.add_argument("--windows",type=Path,default=Path(".work/nezha-windows"))
    ap.add_argument("--out",type=Path,default=ROOT)
    a=ap.parse_args()
    make(a.split,a.windows,a.out/("nezha-"+a.split+".json.gz"))
