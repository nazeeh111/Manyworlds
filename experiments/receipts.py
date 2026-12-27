"""Compact one traceable row per incident and verify the archive by readback."""
import argparse
import gzip
import json
from pathlib import Path
from .io import read,write,sha
from manyworlds.model import canonical


def archive(source,name,dest):
    folder=source/name
    if len(list(folder.glob("test-*.json")))!=384:
        raise ValueError(f"incomplete {name} receipts")
    data=[read(folder/f"test-{i:04d}.json") for i in range(384)]
    for i,row in enumerate(data):
        key=f"test-{i:04d}"
        if name=="unisage":
            row["id"]=key
        if row["id"]!=key:
            raise ValueError("incident ordering")
    target=dest/(name+".jsonl.gz")
    payload=gzip.compress(b"".join(canonical(row)+b"\n" for row in data),mtime=0)
    if target.exists() and target.read_bytes()!=payload:
        raise ValueError("different output already exists. Supply a clean --out directory.")
    target.write_bytes(payload)
    if list(archived(dest,name))!=data:
        raise AssertionError("receipt readback did not match")
    print(name,len(data),sha(target))


def archived(folder,name):
    with gzip.open(Path(folder)/(name+".jsonl.gz"),"rb") as f:
        for line in f:
            yield json.loads(line)


def unpack_sage(folder,out):
    """Rebuild only the cached ranking side, for an offline rerun."""
    for record in archived(folder,"unisage"):
        key=record.pop("id")
        if key not in {f"test-{i:04d}" for i in range(384)}:
            raise ValueError("invalid key")
        target=out/(key+".json")
        if target.exists() and read(target)!=record:
            raise ValueError("local sampler output differs")
        write(target,record)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,default=Path(".work/runs"))
    ap.add_argument("--out",type=Path,default=Path("results"))
    ap.add_argument("names",nargs="+",choices=["checks","cases","unisage"])
    ns=ap.parse_args()
    ns.out.mkdir(exist_ok=True,parents=True)
    for name in ns.names:
        archive(ns.source,name,ns.out)
        if name=="checks":
            write(ns.out/"challenge.json",read(ns.source/"challenge.json"))
