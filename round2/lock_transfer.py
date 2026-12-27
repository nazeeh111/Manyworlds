"""Record the external adaptation protocol before later-day scoring."""
import argparse
import json
from pathlib import Path
import time

from experiments.io import read, sha

LOCK=Path("v2/data/transfer-freeze.json")
FILES=("docs/transfer-v2.md","round2/nezha_source.py","round2/nezha_features.py","round2/transfer.py",
       "round2/fit_transfer.py","round2/lock_transfer.py","manyworlds/v2/model.py","manyworlds/v2/audit.py",
       "manyworlds/model.py","v2/weights/joint.json","v2/weights/transfer.json","v2/data/nezha.lock.json",
       "v2/data/nezha-early.json.gz","v2/results/nezha-early.json")


def verify():
    obj=read(LOCK)
    if obj["files"]!={p:sha(p) for p in FILES} or obj["episodes"]!=49:
        raise ValueError("external commitment mismatch")
    return sha(LOCK)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--create",action="store_true")
    a=ap.parse_args()
    if a.create:
        if any(Path("v2").glob("*/nezha-later*")):
            raise ValueError("later features already present")
        obj={"episodes":49,"time_ns":time.time_ns(),"files":{p:sha(p) for p in FILES}}
        with LOCK.open("x") as f:
            f.write(json.dumps(obj,indent=2,sort_keys=True)+"\n")
    print(verify())
