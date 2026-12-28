"""Prospective commitment: exact file bytes, acquisition order, design and fixed budget."""
import argparse
import time
from pathlib import Path

from experiments.io import read,sha,write
from manyworlds.model import digest,require
from round2.freeze import verify as verify_previous
from .capture import ARMS,DATA,STRATA,design
from .calibrate import WEIGHTS,GATE

FILE=DATA/"freeze.json"
FILES=["docs/brief.md","docs/plan-v3.md","checker.py","check_v2.py","check_v3.py",
       "formal/TwoSurvivors.lean","tests/test_v3.py","v2/data/freeze.json","experiments/duality.cpp",
       "experiments/owner.cpp","round2/collector.py","round2/cpu.py","round2/capture.py",
       "round2/train.py","round2/native.py","experiments/unisage.lock.json",
       "v3/results/cal-validation.json","v3/results/stress.json","requirements-train.txt","requirements-unisage.txt"]
FILES+=["manyworlds/v3/"+p+".py" for p in ("__init__","archive","audit","count","gate","model")]
FILES+=["round3/"+p+".py" for p in ("__init__","calibrate","capture","freeze","native","refine",
                                      "retention","samplers","stress","timing","train","trial","validate")]
FILES+=["v3/weights/"+s for s in ("ablate.json","candidates.json.gz","deployed.json","development.json",
                                  "erm.json","gate.json","model.json","residuals.json.gz","selection.json")]
FILES+=["v3/data/cal."+suffix for suffix in ("capture.json","jsonl.gz","labels.json")]


def plan():
    return dict(arms=list(ARMS),strata=list(STRATA),windows=768,traces_per_window=48,
                maximum_budget=48,raw_check_through=2,raw_survivor_check_through=2,
                plans=digest(list(design("test"))),files={f:sha(f) for f in sorted(FILES)})


def verify(before=False):
    verify_previous()
    record=read(FILE)
    t=record.pop("sealed_ns")
    require(record==plan(),"v3 commitment mismatch")
    cal=read(DATA/"cal.capture.json")
    require(cal["end_ns"]<t and cal["start_ns"]>read("v2/data/test.capture.json")["end_ns"],
            "calibration order")
    if before:
        require(not any(DATA.glob("test.*")),"new test already present")
    else:
        test=read(DATA/"test.capture.json")
        require(test["start_ns"]>t and test["windows"]==768 and test["traces"]==110592 and
                sha(DATA/"test.jsonl.gz")==test["raw_sha256"] and
                sha(DATA/"test.labels.json")==test["labels_sha256"],"trial binding")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--seal",action="store_true")
    p.add_argument("--before",action="store_true")
    a=p.parse_args()
    if a.seal:
        require(not FILE.exists() and not any(DATA.glob("test.*")),"cannot overwrite an existing study")
        record=plan()
        write(FILE,dict(record,sealed_ns=time.time_ns()))
    verify(a.before or a.seal)
    print("verified",sha(FILE))
