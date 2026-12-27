"""Extract the float32 seed networks using the frozen training function.

The deployed lookup table is authoritative. Export only if compiling the
networks reproduces every integer in that pre-collection artifact.
"""
import argparse
import gzip
import json
from pathlib import Path
from unittest.mock import patch
from .io import read,sha
from . import train
from manyworlds.model import canonical
import torch
import torch.nn.functional as F

ARTIFACTS=("joint","matched","best_erm")


def compile_parameters(item,grid):
    outputs=[]
    with torch.no_grad():
        for seed,values in item["members"].items():
            params={k:torch.tensor(v,dtype=torch.float32) for k,v in values.items()}
            if sum(t.numel() for t in params.values())!=833:
                raise ValueError("wrong parameter count")
            h=grid
            for group in ("0","2","4"):
                h=F.linear(h,params[group+".weight"],params[group+".bias"])
                if group!="4":
                    h=F.silu(h)
            outputs.append(F.softplus(h.flatten()).clamp(max=4095/train.SCALE))
        result=(torch.stack(outputs).mean(0)*train.SCALE).round().long()
        result[0]=0
        return result.tolist()


def validate(bundle):
    grid=train.domain()
    if set(bundle["models"])!=set(ARTIFACTS):
        raise ValueError("incomplete model set")
    for name,item in bundle["models"].items():
        p=Path("weights")/(name+".json")
        expected=read(p)
        if item["artifact_sha256"]!=sha(p) or set(item["members"])!=set(map(str,train.SEEDS)):
            raise ValueError("wrong seed set or model for "+name)
        if compile_parameters(item,grid)!=expected["votes"]:
            raise AssertionError("integer table differs "+name)
        print("byte-exact vote table",name,len(expected["votes"]),flush=True)


def export(folder):
    key,ref=next(train.stream(folder,"train"))
    cuts=train.calibrate(ref)
    if key!="reference" or cuts!=read("weights/joint.json")["cuts_ns"]:
        raise ValueError("calibration mismatch")
    x,y=train.corpus(folder,"train",cuts)
    grid=train.domain()
    print("input",x.shape,flush=True)
    bundle={"format":"manyworlds-networks/1","dtype":"float32","models":{}}
    factory=train.nn.Sequential
    for name in ARTIFACTS:
        p=Path("weights")/(name+".json")
        spec=read(p)
        members={}
        mode=spec["training"]["recipe"].split("-")[0]
        for seed in train.SEEDS:
            captured=[]
            def record(*layers):
                network=factory(*layers)
                captured.append(network)
                return network
            # Observe construction, without changing the model, data or optimizer.
            with patch.object(train.nn,"Sequential",record):
                out,curve=train.fit(x,y,spec["rank"],mode,seed,grid)
            if len(captured)!=1:
                raise ValueError("unexpected training structure")
            params={k:v.detach().cpu().tolist() for k,v in captured[0].state_dict().items()}
            members[str(seed)]=params
            print(spec["training"]["recipe"],seed,curve[-1],flush=True)
        item={"artifact_sha256":sha(p),"members":members}
        if compile_parameters(item,grid)!=spec["votes"]:
            raise AssertionError("could not reproduce precommit "+name)
        bundle["models"][name]=item
    return bundle


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--out",type=Path,default=Path("weights/networks.json.gz"))
    ap.add_argument("--verify",action="store_true")
    ns=ap.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if not ns.verify:
        if ns.out.exists():
            ap.error("use a new output path or --verify")
        bundle=export(ns.data)
        validate(bundle)
        ns.out.write_bytes(gzip.compress(canonical(bundle)+b"\n",mtime=0))
    with gzip.open(ns.out) as f:
        validate(json.load(f))


if __name__=="__main__":
    main()
