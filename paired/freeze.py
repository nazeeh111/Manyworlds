"""Independent prospective lock for the repeat experiment."""
import argparse
import time
from manyworlds.model import digest,require
from experiments.io import read,write,sha
from round3.freeze import verify as earlier
from .acquire import plans,ROOT,FOLDER,WINDOWS
from .trial import BANK,WEIGHTS,GATE
from pathlib import Path

LOCK=FOLDER/"freeze.json"
FILES=["paired/"+k+".py" for k in ("__init__","acquire","gates","learn","trial","freeze")]
FILES+=["docs/paired-plan.md","docs/v3-amendment.md","check_counts.py","round3/supplement.py",
        "round3/report.py","v3/data/freeze.json","v3/data/test.jsonl.gz","v3/data/test.labels.json",
        "v3/data/test.capture.json","v3/results/summary.json",str(BANK),str(WEIGHTS),str(GATE),
        str(ROOT/"weights/selection.json")]


def manifest():
    return dict(files={p:sha(p) for p in FILES},design=digest(list(plans())),windows=WINDOWS,controls=192,
                incident_windows=768,raw_budget=2,profile=48)


def verify(before=False):
    earlier()
    x=read(LOCK)
    t=x.pop("sealed_ns")
    require(x==manifest() and read("v3/data/test.capture.json")["end_ns"]<t,"replication freeze")
    if before:
        require(not any(FOLDER.glob("test.*")),"new trial already exists")
    else:
        m=read(FOLDER/"test.capture.json")
        require(t<m["start_ns"]<m["end_ns"] and m["windows"]==WINDOWS and not m["smoke"] and
                sha(FOLDER/"test.jsonl.gz")==m["raw_sha256"] and sha(FOLDER/"test.labels.json")==m["labels_sha256"],
                "replication chronology")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--seal",action="store_true")
    p.add_argument("--before",action="store_true")
    a=p.parse_args()
    if a.seal:
        require(not LOCK.exists() and not any(FOLDER.glob("test.*")),"not a new cohort")
        write(LOCK,dict(manifest(),sealed_ns=time.time_ns()))
    verify(before=a.seal or a.before)
    print("verified",sha(LOCK))
