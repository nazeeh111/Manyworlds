"""Use earlier public observations as development data. Keep the next deck separate."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from experiments.io import labels,sha,write,read,stream
from manyworlds.model import parse,features,require,canonical,digest
from manyworlds.v3 import Model
from paired.trial import FOLDER,WEIGHTS as PRIOR
from round3.capture import DATA,stream as triplets

ROOT=Path("v3/economy")
WEIGHTS=ROOT/"weights"
CACHE=Path(".work/economy/development.gz")
HOLDOUT=ROOT/"data"


def binding():
    return {str(f):sha(f) for f in (PRIOR, Path("manyworlds/model.py"),Path("economy/inputs.py"),
        *(p/k for p in (DATA,FOLDER) for k in ("test.jsonl.gz","test.labels.json")))}


def observations():
    source=labels(DATA,"test")
    for i,row in enumerate(triplets("test")):
        yield "triplet",i,row["arms"]["incident"],source[row["id"]]
    source=labels(FOLDER,"test")
    for i,(key,x) in enumerate(stream(FOLDER,"test")):
        if source[key]["service"] is not None:
            yield "paired",i,x,source[key]


def preparation(cache=CACHE):
    stamp=binding()
    if cache.exists():
        with gzip.open(cache,"rt") as f:
            obj=json.load(f)
        require(stamp==obj["source"],"stale development data")
        return obj
    fit=[]
    dev=[]
    m=Model.read(PRIOR)
    blocks=Counter()
    for source,i,obs,y in observations():
        x=[features(parse(o),m.services,m.cuts) for o in obs]
        b=source,y["stratum"]
        item=[x,m.services.index(y["service"]),source,i]
        (dev if blocks[b]%4==0 else fit).append(item)
        blocks[b]+=1
        if (len(fit)+len(dev))%192==0:
            print(source,len(fit),len(dev),flush=True)
    require(len(fit)==1152 and len(dev)==384 and set(blocks.values())=={192},"fit split")
    payload=dict(source=stamp,fit=fit,dev=dev)
    cache.parent.mkdir(parents=True,exist_ok=True)
    tmp=cache.with_suffix(".partial")
    tmp.write_bytes(gzip.compress(canonical(payload),mtime=0))
    tmp.replace(cache)
    return payload


if __name__=="__main__":
    data=preparation()
    print(digest(data))
