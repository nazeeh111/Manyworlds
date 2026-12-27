"""Public pre-collection commitment for the second Relay trial."""
import argparse
from pathlib import Path
import json
import time

from experiments.freeze import verify as check_v1
from experiments.io import sha, read
from .capture import STRATA

FILE=Path("v2/data/freeze.json")
BASE=[
    "docs/brief.md","docs/plan-v2.md","data/freeze.json","checker.py","check_v2.py","check_archive.py",
    "manyworlds/__init__.py","manyworlds/model.py","manyworlds/audit.py","manyworlds/retention.py",
    "manyworlds/otlp.py","experiments/capture.py","experiments/challenge.py","experiments/collector.py",
    "experiments/derive.py","experiments/freeze.py","experiments/io.py","experiments/native.py",
    "experiments/policies.py","experiments/train.py","experiments/unisage.py","experiments/unisage.lock.json",
    "experiments/reference2.cpp","experiments/waves.cpp","weights/joint.json",
    "v2/otel/collector.yaml","v2/otel/rule.json","v2/weights/joint.json","v2/weights/erm.json",
    "v2/weights/pooled.json","v2/weights/networks.json.gz","v2/weights/development.json",
    "v2/data/train.capture.json","v2/data/dev.capture.json",
]
BASE += ["manyworlds/v2/"+s+".py" for s in ("__init__","__main__","model","audit","archive")]
BASE += ["round2/"+s+".py" for s in ("__init__","capture","challenge","corpus","derive","evaluate",
                                     "freeze","native","policies","train","unisage","validate")]


def verify(later=True):
    check_v1()
    record=read(FILE)
    if (record["budget"]!=2 or record["test"]!={"count":768,"observations":48,"subset":"all"}
            or set(BASE)!=set(record["files"])):
        raise ValueError("incomplete v2 commitment")
    for path,digest in record["files"].items():
        if sha(path)!=digest:
            raise ValueError("commitment failed for "+path)
    before=read("data/test.capture.json")["end_ns"]
    for split in (["train","dev","test"] if later else ["train","dev"]):
        source=FILE.parent
        m=read(source/(split+".capture.json"))
        seed,strata=STRATA[split]
        if (m["split"]!=split or m["observations"]!=48 or m["seed"]!=seed or
                m["count"]!=sum(n for _,n in strata) or m["generator"]!=sha("round2/capture.py")
                or m["workers"]!=sha("experiments/capture.py")):
            raise ValueError("inconsistent capture protocol")
        if not before<m["start_ns"]<m["end_ns"]:
            raise ValueError("capture order")
        if split=="test":
            if m["start_ns"]<=record["time_ns"]:
                raise ValueError("premature capture")
        elif m["end_ns"]>=record["time_ns"]:
            raise ValueError("late development data")
        for ext,k in (("jsonl.gz","raw_sha256"),("labels.json","labels_sha256")):
            if sha(source/(split+"."+ext))!=m[k]:
                raise ValueError("capture digest")
        before=m["end_ns"]
    return record


def create():
    if FILE.exists() or any(FILE.parent.glob("test.*")):
        raise FileExistsError("do not replace the commitment or recapture the test")
    data={"files":{p:sha(p) for p in BASE},"time_ns":time.time_ns(),"budget":2,
          "test":{"count":768,"observations":48,"subset":"all"}}
    with FILE.open("x") as f:
        f.write(json.dumps(data,indent=2,sort_keys=True)+"\n")
    verify(False)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--create",action="store_true")
    ap.add_argument("--before-test",action="store_true")
    args=ap.parse_args()
    if args.create:
        create()
    else:
        verify(not args.before_test)
    print("verified",sha(FILE))
