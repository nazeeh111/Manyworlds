"""Prepare trace-local training inputs. Test files never enter this pipeline."""
import gzip
import json
from pathlib import Path
import statistics

from experiments.capture import SERVICES
from experiments.io import labels, sha, stream
from manyworlds.model import features, parse, wire_size

CACHE=Path(".work/v2-inputs.json.gz")
ROOTS=(Path("data"),Path("v2/data"))


def bins(reference):
    times={s:[] for s in SERVICES}
    for obs in reference:
        for s,ns,_ in parse(obs)[1]:
            if s in times:
                times[s].append(ns)
    cuts={}
    for s,v in times.items():
        center=max(4000,int(statistics.median(v)))
        cuts[s]=[int(center*2**((i-4)/2.8))+i*1000 for i in range(23)]
    return cuts


def inputs():
    files=[str(folder/(split+"."+suffix)) for folder in ROOTS for split in ("train","dev")
           for suffix in ("jsonl.gz","labels.json","capture.json")]
    files.extend(["round2/corpus.py","manyworlds/model.py","experiments/capture.py","experiments/io.py"])
    return {name:sha(name) for name in files}


def prepare():
    data={"splits":{"train":[],"dev":[]}}
    tag,ref=next(stream("data","train"))
    if tag!="reference":
        raise ValueError("missing training reference")
    cuts=data["cuts_ns"]=bins(ref)
    for folder in ROOTS:
        for split in data["splits"]:
            y=labels(folder,split)
            seen=set()
            for key,obs in stream(folder,split):
                if key=="reference":
                    continue
                if key in seen:
                    raise ValueError("duplicate incident")
                seen.add(key)
                codes=[features(parse(o),SERVICES,cuts) for o in obs]
                sizes=[wire_size(o) for o in obs]
                data["splits"][split].append([codes,SERVICES.index(y[key]["service"]),sizes])
                if len(seen)%120==0:
                    print(folder,split,len(seen),flush=True)
            if set(y)!=seen:
                raise ValueError("labels and records differ")
    data["files"]=inputs()
    CACHE.parent.mkdir(exist_ok=True)
    tmp=CACHE.with_suffix(".partial")
    with gzip.open(tmp,"wt",compresslevel=2) as f:
        json.dump(data,f,separators=(",",":"))
    tmp.replace(CACHE)
    return data


def load():
    if not CACHE.exists():
        return prepare()
    with gzip.open(CACHE,"rt") as f:
        data=json.load(f)
    if data["files"]!=inputs():
        raise ValueError("local input cache out of date, run python -m round2.corpus")
    return data


if __name__=="__main__":
    prepare()
