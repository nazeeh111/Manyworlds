"""Extra calibration windows and a new prospective Relay trial.

The original split, worker programs and OTLP encoder are frozen in v1.
The first 576 test windows use the original generator exactly. The last
192 introduce observability loss or a second, less frequent disturbance.
"""
import argparse
import gzip
import json
from pathlib import Path
import random
import time

from experiments.capture import KINDS, N, ROUTES, SERVICES, Store, schedule
from experiments.io import sha, write

OUTPUT = Path("v2/data")
# Each stratum is independently balanced over service and injection type.
STRATA = {
    "train": (82181, [("shift",240), ("overlap",120), ("loss",120)]),
    "dev":   (90637, [("shift",144), ("overlap",72), ("loss",72)]),
    "test":  (143873,[("ordinary",288), ("shift",288), ("overlap",96), ("loss",96)]),
}


def disturb(paths, actions, target, effect, rng):
    """A smaller, unrelated incident with a different owner."""
    other = rng.choice([s for s in SERVICES if s != target])
    eligible = [i for i,p in enumerate(paths) if other in ROUTES[p] and other not in actions[i]]
    n = min(len(eligible), max(1, (len(effect)-1)//2))
    kind = rng.choice(KINDS)
    indices = sorted(rng.sample(eligible,n))
    for i in indices:
        actions[i][other] = (kind, rng.randint(110,770))
    return {"service":other, "type":kind, "indices":indices}


def loss(obs,rng):
    # Gateway observations remain. A collector may miss the worker's
    # status attribute or its log independently of the injected service.
    def worker(resource):
        return resource["resource"]["attributes"][0]["value"]["stringValue"]!="gateway"
    groups=obs["logs"]["resourceLogs"]
    groups[:]=[g for g in groups if not worker(g) or rng.random()>=0.55]
    for group in obs["traces"]["resourceSpans"]:
        if worker(group) and rng.random()<0.4:
            group["scopeSpans"][0]["spans"][0].pop("status",None)


def capture(split, folder=OUTPUT):
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.glob(split+".*")):
        raise FileExistsError("choose a new directory or verify the existing capture")
    if split=="test":
        from .freeze import verify
        verify(later=False)
    seed,strata=STRATA[split]
    rng=random.Random(seed)
    corruption=random.Random(seed+1)
    metadata={"seed":seed,"split":split,"start_ns":time.time_ns(),"observations":N,
              "generator":sha(__file__),"workers":sha("experiments/capture.py"),
              "count":sum(n for _,n in strata)}
    part=folder/(split+".jsonl.gz.partial")
    labels={}
    with part.open("xb") as raw, gzip.GzipFile(filename="",fileobj=raw,mode="wb",compresslevel=5,mtime=0) as output, Store() as store:
        for _ in range(12):
            store.request("confirm",{},rng,False)
        for group,count in strata:
            if count%(len(SERVICES)*len(KINDS)):
                raise ValueError("unbalanced stratum")
            deck=[]
            for _ in range(count):
                if not deck:
                    deck=[(s,k) for s in SERVICES for k in KINDS]
                    rng.shuffle(deck)
                target,kind=deck.pop()
                shifted=group!="ordinary"
                if split=="test" and shifted and kind=="compute":
                    kind="scan"
                paths,tasks,indices=schedule(rng,N,target,kind,shifted)
                truth={"stratum":group,"type":kind,"service":target,"injected_indices":indices}
                if group=="overlap":
                    truth["secondary"]=disturb(paths,tasks,target,indices,corruption)
                obs=[store.request(p,t,rng,shifted) for p,t in zip(paths,tasks)]
                if group=="loss":
                    for o in obs:
                        loss(o,corruption)
                key=f"{split}-{len(labels):04d}"
                labels[key]=truth
                output.write((json.dumps({"id":key,"observations":obs},separators=(",",":"))+"\n").encode())
                if len(labels)%48==0:
                    print(split,len(labels),group,flush=True)
    metadata.update(end_ns=time.time_ns(),raw_sha256=sha(part))
    part.rename(folder/(split+".jsonl.gz"))
    label_file=folder/(split+".labels.json")
    write(label_file,labels)
    metadata["labels_sha256"]=sha(label_file)
    write(folder/(split+".capture.json"),metadata)
    print(metadata,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("split",choices=STRATA)
    ap.add_argument("--out",type=Path,default=OUTPUT)
    args=ap.parse_args()
    capture(args.split,args.out)
