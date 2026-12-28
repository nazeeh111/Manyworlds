"""Additional replication checks: solver queries and the real Collector.

Run after diagnosis. These do not enter model or threshold selection.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import islice
from pathlib import Path
import subprocess

from experiments.collector import replay
from experiments.io import read,write,sha,stream,labels
from manyworlds.model import digest,parse,require
from manyworlds.retention import static_keep
from round2.collector import CFG,RULE
from round3.solver import encode
from .trial import RUN,WEIGHTS,FOLDER
from .freeze import verify


def solver(root,binary,start,step):
    version=subprocess.check_output([binary,"--version"],text=True).strip()
    folder=root/"solver"
    folder.mkdir(exist_ok=True,parents=True)
    spec=read(WEIGHTS)
    for i,(key,obs) in enumerate(stream(FOLDER,"test")):
        if i%step!=start:
            continue
        data=read(root/"diagnosis"/(key+".json"))
        payload,expected=encode(spec,obs,data["result"])
        report=dict(id=key,hash=sha256(payload.encode()).hexdigest(),version=version,answers=expected)
        path=folder/(key+".json")
        if path.exists():
            require(read(path)==report,"solver drift")
            continue
        response=subprocess.run([binary,"-in"],input=payload,text=True,capture_output=True,timeout=180)
        require(response.returncode==0 and not response.stderr and response.stdout.split()==expected,
                "unexpected answer on "+key+" "+response.stdout[:120])
        tmp=path.with_suffix(".partial")
        write(tmp,report)
        tmp.replace(path)
        if (i-start)%(step*48)==0:
            print(key,version,flush=True)


def collector(root,binary):
    folder=root/"collector"
    folder.mkdir(exist_ok=True,parents=True)
    config=read(RULE)
    signal=stream(FOLDER,"test")
    truth=labels(FOLDER,"test")
    kept={}
    controls={}
    tot=Counter()
    setup=dict(config=sha(CFG),rule=sha(RULE),binary=sha(binary),input=sha(FOLDER/"test.jsonl.gz"))
    while True:
        batch=list(islice(signal,48))
        if not batch:
            break
        path=folder/(batch[0][0]+".json")
        if not path.exists():
            tmp=path.with_suffix(".partial")
            replay(binary,CFG,config,[a for _,obs in batch for a in obs],tmp,timeout=900)
            record=read(tmp)
            write(tmp,dict(record,setup=setup))
            tmp.replace(path)
        record=read(path)
        require(record["setup"]==setup and not record["mismatches"] and
                record["observations"]==48*len(batch),"Collector receipt")
        ids=set(record["selected_ids"])
        n=0
        for key,obs in batch:
            indices=[i for i,o in enumerate(obs) if parse(o)[0] in ids]
            require(indices==[i for i,o in enumerate(obs) if static_keep(o,config)],"rule decision")
            n+=len(indices)
            dest=kept if truth[key]["service"] else controls
            dest[key]=indices
        require(n==len(ids)==record["traces"],"ID accounting")
        tot.update({k:record[k] for k in ("observations","traces","spans","logs","staged","mismatches")})
        print(tot["observations"],"traces",flush=True)
    require(len(kept)==768 and len(controls)==192,"cohort size")
    write(root/"collector.json",dict(setup=setup,version=record["collector"],totals=tot,
                                    keep_sha256=digest(kept),controls_sha256=digest(controls)))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=("solver","collector"))
    ap.add_argument("binary",type=Path)
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    a=ap.parse_args()
    verify()
    require(0<=a.start<a.step,"shards")
    if a.mode=="collector":
        collector(a.out,a.binary)
    else:
        solver(a.out,a.binary,a.start,a.step)
