"""Local pre-collection commitment. No file is overwritten on a second freeze."""
import argparse
import json
from pathlib import Path
import time
from .io import read,sha

FILES = [
    "docs/brief.md","docs/plan.md","checker.py",
    "manyworlds/model.py","manyworlds/audit.py","manyworlds/pairs.py","manyworlds/retention.py",
    "experiments/capture.py","experiments/train.py","experiments/io.py","experiments/derive.py",
    "experiments/collector.py","experiments/unisage.py","experiments/unisage.lock.json",
    "experiments/kernels.cpp","experiments/fresh.cpp","experiments/native.py",
    "experiments/policies.py","experiments/freeze.py","experiments/challenge.py",
    "weights/joint.json","weights/matched.json","weights/best_erm.json","weights/development.json",
    "otel/collector.yaml","otel/rule.json",
    "data/train.capture.json","data/dev.capture.json",
]


def verify(root=Path("."),later=True):
    freeze=read(root/"data/freeze.json")
    if set(freeze["files"])!=set(FILES):
        raise ValueError("incomplete freeze")
    for name,value in freeze["files"].items():
        if sha(root/name)!=value:
            raise ValueError("frozen file changed: "+name)
    base=freeze["time_ns"]
    previous=0
    for split in (["train","dev","test"] if later else ["train","dev"]):
        m=read(root/f"data/{split}.capture.json")
        if not previous<m["start_ns"]<m["end_ns"]:
            raise ValueError("capture order")
        if (split=="test" and m["start_ns"]<=base) or (split!="test" and m["end_ns"]>=base):
            raise ValueError("chronology")
        if m["generator"]!=freeze["files"]["experiments/capture.py"]:
            raise ValueError("generator drift")
        previous=m["end_ns"]
        for suffix,field in [("jsonl.gz","raw_sha256"),("labels.json","labels_sha256")]:
            if sha(root/f"data/{split}.{suffix}")!=m[field]:
                raise ValueError("capture mismatch")
    return freeze


def commit():
    if any(Path("data").glob("test.*")):
        raise ValueError("later data already present")
    obj={"files":{f:sha(f) for f in FILES},"time_ns":time.time_ns(),"budget":2,
         "test":{"count":384,"subset":"all","observations":48}}
    with Path("data/freeze.json").open("x") as f:
        f.write(json.dumps(obj,indent=2,sort_keys=True)+"\n")
    verify(later=False)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--create",action="store_true")
    ap.add_argument("--before-test",action="store_true")
    args=ap.parse_args()
    if args.create:
        commit()
    else:
        verify(later=not args.before_test)
    print("verified",sha("data/freeze.json"))
