"""Run the official Collector file pipelines in small, isolated replay directories."""
import argparse
from collections import Counter
from itertools import islice
from pathlib import Path
import signal
import subprocess
import time

from experiments.collector import replay
from experiments.io import read,sha,stream,write
from manyworlds.model import records,require
from manyworlds.otlp import write_requests
from .configure import CFG,check_config
from .trial import FOLDER

FOLDER_WIRE=Path(".work/paired-wire")
PROTO=Path("paired/wire.yaml")


def frames(path):
    with path.open("rb") as f:
        while header:=f.read(4):
            require(len(header)==4,"incomplete frame length")
            size=int.from_bytes(header,"big")
            require(0<size<=2**23,"unexpected frame size")
            b=f.read(size)
            require(len(b)==size,"incomplete frame")
            yield b


def words(b):
    """Subset of protobuf wire types needed by the OTLP envelopes."""
    at=0
    def integer():
        nonlocal at
        y=0
        for offset in range(0,70,7):
            byte=b[at]
            at+=1
            y|=(byte&127)<<offset
            if byte<128:
                return y
        raise ValueError("overlong integer")
    while at<len(b):
        index,kind=divmod(integer(),8)
        require(index>0 and kind in (0,1,2,5),"wire key")
        if kind==0:
            value=integer()
        else:
            size=integer() if kind==2 else 8 if kind==1 else 4
            value=b[at:at+size]
            require(len(value)==size,"incomplete field")
            at+=size
        yield index,value


def members(batch,kind):
    """Read trace and span IDs independently of the Collector using OTLP fields."""
    for key,resource in words(batch):
        require(key==1,"unexpected top-level resource field")
        for field,scope in words(resource):
            if field!=2:
                continue
            for f,record in words(scope):
                if f==2:
                    item=dict(words(record))
                    j=1 if kind=="traces" else 9
                    yield item[j].hex(),item[j+1].hex()


def index(directory,kind,obs):
    expected=Counter((r["traceId"],r["spanId"]) for o in obs for s,r in records(o[kind],kind))
    found=Counter()
    by_id={}
    for batch in frames(directory/(kind+".pb")):
        entries=list(members(batch,kind))
        ids={x[0] for x in entries}
        require(len(ids)==1,"expected one trace per emitted signal")
        trace=ids.pop()
        require(trace not in by_id,"duplicate frame")
        by_id[trace]=batch
        found.update(entries)
    require(expected==found,"wrong Collector ID multiset")
    return by_id


def complete(directory,kind,expected):
    path=directory/(kind+".pb")
    if not path.is_file():
        return False
    try:
        return sum(1 for _ in frames(path))>=expected
    except ValueError:
        return False


def transcode(binary,obs,directory):
    write_requests(obs,directory)
    cmd=[str(binary.resolve()),"--config",str(PROTO.resolve())]
    subprocess.run([cmd[0],"validate",*cmd[1:]],cwd=directory,check=True)
    log=directory/"collector.log"
    with log.open("w") as f:
        proc=subprocess.Popen(cmd,cwd=directory,stdout=f,stderr=subprocess.STDOUT)
        try:
            t=time.monotonic()
            while time.monotonic()-t<900:
                if proc.poll() is not None:
                    raise RuntimeError(log.read_text()[-1200:])
                if all(complete(directory,k,len(obs)) for k in ("traces","logs")):
                    break
                time.sleep(.5)
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=60)
    require(proc.returncode==0,"Collector error")
    return {k:len(index(directory,k,obs)) for k in ("traces","logs")}


def batches(count=96):
    items=stream(FOLDER,"test")
    while batch:=list(islice(items,count)):
        yield batch[0][0],batch,[o for key,obs in batch for o in obs]


def run(binary,folder,smoke):
    version=subprocess.check_output([str(binary.resolve()),"--version"],text=True).strip()
    rule=check_config()
    stamp=dict(version=version,config=sha(CFG),proto=sha(PROTO),binary=sha(binary),
               raw=sha(FOLDER/"test.jsonl.gz"),runner=sha(__file__))
    folder.mkdir(exist_ok=True,parents=True)
    for key,batch,obs in batches(2 if smoke else 96):
        p=folder/(key+".json")
        directory=folder/key
        sel=folder/(key+".selected.json")
        if p.exists():
            prior=read(p)
            require(prior["stamp"]==stamp and sha(sel)==prior["selection"] and
                    prior["frames"]=={k:sha(directory/(k+".pb")) for k in ("traces","logs")},"stale batch")
        else:
            if not sel.exists():
                replay(binary,CFG,rule,obs,sel,timeout=900)
            if not directory.exists():
                transcode(binary,obs,directory)
            framesums={}
            for k in ("traces","logs"):
                require(len(index(directory,k,obs))==len(obs),"lost payload")
                framesums[k]=sha(directory/(k+".pb"))
            meta=read(sel)
            require(meta["observations"]==len(obs) and meta["config_sha256"]==stamp["config"] and
                    meta["collector"]==version and meta["mismatches"]==0,"tail-sampling receipt")
            write(p,dict(stamp=stamp,selection=sha(sel),frames=framesums,observations=len(obs)))
        print(key,len(obs),"IDs checked for both signals",flush=True)
        if smoke:
            break


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("binary",type=Path)
    p.add_argument("--out",type=Path,default=FOLDER_WIRE)
    p.add_argument("--smoke",action="store_true")
    a=p.parse_args()
    require(not a.smoke or a.out.resolve()!=FOLDER_WIRE.resolve(),"use an independent smoke directory")
    run(a.binary,a.out,a.smoke)
