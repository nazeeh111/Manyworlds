"""Run the real Collector on every saved trial window in bounded chunks."""
import argparse
from collections import Counter
import hashlib
import itertools
from pathlib import Path

from experiments.collector import replay
from experiments.io import read, sha, stream, write
from manyworlds.model import canonical, parse
from .challenge import DATA, RUN

CFG=Path("v2/otel/collector.yaml")
RULE=Path("v2/otel/rule.json")


def run(binary,folder,dest,batch):
    if not 1<=batch<=96:
        raise ValueError("batch size must be 1 to 96")
    rule=read(RULE)
    stream_in=iter(stream(DATA,"test"))
    total=Counter()
    versions=set()
    records={}
    parts=folder/"collector"
    parts.mkdir(exist_ok=True,parents=True)
    stamp=dict(config=sha(CFG),rule=sha(RULE),binary=sha(binary),batch=batch,
               capture=read(DATA/"test.capture.json")["raw_sha256"])
    while True:
        windows=list(itertools.islice(stream_in,batch))
        if not windows:
            break
        key=windows[0][0]
        obs=[o for _,group in windows for o in group]
        output=parts/(key+".json")
        if not output.exists():
            tmp=output.with_suffix(".partial")
            replay(binary,CFG,rule,obs,tmp,timeout=900)
            payload=read(tmp)
            write(tmp,dict(payload,**stamp))
            tmp.replace(output)
        result=read(output)
        if (any(result[k]!=v for k,v in stamp.items()) or result["mismatches"] or
                result["config_sha256"]!=stamp["config"] or result["observations"]!=len(obs)):
            raise ValueError("inconsistent collector checkpoint")
        versions.add(result["collector"])
        selected=set(result["selected_ids"])
        matched=0
        for name,items in windows:
            ids=[parse(o)[0] for o in items]
            indices=[i for i,v in enumerate(ids) if v in selected]
            records[name]=indices
            matched+=len(indices)
        if not matched==len(selected)==result["traces"]:
            raise ValueError("ambiguous trace identity")
        total.update({k:result[k] for k in ("observations","traces","spans","logs","staged","mismatches")})
        print("matched",len(records),dict(total),flush=True)
    if len(versions)!=1 or len(records)!=768 or total["observations"]!=36864:
        raise ValueError("incomplete collector validation")
    write(dest,dict(**stamp,version=versions.pop(),totals=dict(total),windows=len(records),
                    keep_sha256=hashlib.sha256(canonical(records)).hexdigest()))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=Path)
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--dest",type=Path,default=Path("v2/results/collector.json"))
    ap.add_argument("--batch",type=int,default=48)
    args=ap.parse_args()
    run(args.binary,args.out,args.dest,args.batch)
