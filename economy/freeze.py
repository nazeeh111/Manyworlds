"""Lock the third question, training inputs, predictions and test generator."""
import argparse
import time
from pathlib import Path

from experiments.io import read,write,sha
from manyworlds.model import require,digest
from paired.freeze import verify as previous
from paired.trial import FOLDER,BANK
from .inputs import HOLDOUT,WEIGHTS,binding
from .capture import plans,GROUPS,COUNT

LOCK=HOLDOUT/"freeze.json"


def specification():
    names=["economy/"+p+".py" for p in ("__init__","inputs","learn","capture","freeze","trial")]
    names+=["experiments/trainwork.cpp","experiments/census.cpp","round3/accelerate.py","docs/economy-plan.md",
            "v3/paired/group-files.sha256","v3/paired/results/summary.json",str(BANK),
            str(FOLDER/"test.capture.json"),str(FOLDER/"freeze.json"),str(FOLDER/"validation.json")]
    names.extend(str(WEIGHTS/(s+".json")) for s in ("selection","search","state","accuracy"))
    return dict(schedules=digest(list(plans())),inputs=binding(),files={s:sha(s) for s in names},
                groups=list(GROUPS),windows=COUNT,observations=48,deletions=2)


def verify(before=False):
    previous()
    obj=read(LOCK)
    sealed=obj.pop("sealed_ns")
    require(obj==specification() and sealed>read(FOLDER/"test.capture.json")["end_ns"],"third study lock")
    if before:
        require(not any(HOLDOUT.glob("test.*")),"fresh trial exists")
    else:
        stamp=read(HOLDOUT/"test.capture.json")
        require(not stamp["smoke"] and stamp["windows"]==COUNT and sealed<stamp["start_ns"]<stamp["end_ns"] and
                stamp["raw_sha256"]==sha(HOLDOUT/"test.jsonl.gz") and
                stamp["labels_sha256"]==sha(HOLDOUT/"test.labels.json"),"test binding")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--seal",action="store_true")
    p.add_argument("--before",action="store_true")
    a=p.parse_args()
    if a.seal:
        require(not LOCK.exists() and not any(HOLDOUT.glob("test.*")),"sealed or existing")
        write(LOCK,dict(specification(),sealed_ns=time.time_ns()))
    verify(a.seal or a.before)
    print(sha(LOCK))
