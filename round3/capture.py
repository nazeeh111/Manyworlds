"""Matched three-arm Relay experiment, with no test inputs during calibration.

Each arm executes real worker calls. Same routes, request values, unrelated
noise and missingness. The repair arm removes only the primary program.
"""
import argparse
import gzip
import json
from pathlib import Path
import random
import time

from experiments.capture import KINDS, N, SERVICES, Store, schedule
from experiments.io import sha, write, read
from manyworlds.model import canonical, digest
from round2.capture import disturb

DATA=Path("v3/data")
SEEDS={"cal":314497,"test":384751}
SIZES={"cal":48,"test":192}
STRATA=("ordinary","shift","overlap","loss")
ARMS=("incident","repeat","repair")


def design(split,smoke=0):
    seed=SEEDS[split]
    rng=random.Random(seed)
    plans=[]
    for group in STRATA:
        deck=[]
        for _ in range(smoke or SIZES[split]):
            if not deck:
                deck=[(s,k) for s in SERVICES for k in KINDS]
                rng.shuffle(deck)
            target,mode=deck.pop()
            shift=group!="ordinary"
            if shift and split=="test" and mode=="compute":
                mode="scan"
            route,tasks,effect=schedule(rng,N,target,mode,shift)
            truth=dict(service=target,type=mode,stratum=group,injected_indices=effect)
            if group=="overlap":
                truth["secondary"]=disturb(route,tasks,target,effect,rng)
            orders=[]
            for j in range(N):
                order=list(ARMS)
                rng.shuffle(order)
                orders.append(dict(order=order,request=rng.getrandbits(64),loss=rng.getrandbits(64)))
            plans.append((route,tasks,truth,orders))
    # Interleave strata so a host load change cannot select one entire group.
    rng.shuffle(plans)
    for j,(routes,tasks,truth,orders) in enumerate(plans):
        truth["plan"]=digest([routes,tasks,orders])
        yield f"{split}-{j:04d}",routes,tasks,truth,orders


def commands(call,truth,index,arm):
    actions=call.copy()
    if arm=="repair" and index in truth["injected_indices"]:
        del actions[truth["service"]]
    return actions


def visibility(seed):
    rng=random.Random(seed)
    return {s:(rng.random()<0.4,rng.random()<0.55) for s in SERVICES}


def service(resource):
    return resource["resource"]["attributes"][0]["value"]["stringValue"]


def mask(obs,seed):
    flags=visibility(seed)
    logs=obs["logs"]["resourceLogs"]
    logs[:]=[g for g in logs if not flags.get(service(g),(False,False))[1]]
    for group in obs["traces"]["resourceSpans"]:
        if flags.get(service(group),(False,False))[0]:
            group["scopeSpans"][0]["spans"][0].pop("status",None)


def acquire(app,spec):
    key,routes,tasks,truth,orders=spec
    obs={k:[] for k in ARMS}
    start=time.time_ns()
    for j,(route,call,o) in enumerate(zip(routes,tasks,orders,strict=True)):
        for arm in o["order"]:
            actions=commands(call,truth,j,arm)
            unit=app.request(route,actions,random.Random(o["request"]),truth["stratum"]!="ordinary")
            if truth["stratum"]=="loss":
                mask(unit,o["loss"])
            obs[arm].append(unit)
    return dict(id=key,plan=truth["plan"],start=start,end=time.time_ns(),arms=obs)


def capture(split,folder,stage,smoke):
    if split=="test":
        if smoke:
            raise ValueError("use calibration for smoke checks")
        from .freeze import verify
        verify(before=True)
    if smoke and folder.resolve()==DATA.resolve():
        raise ValueError("use a separate smoke folder")
    folder.mkdir(exist_ok=True,parents=True)
    if any(folder.glob(split+".*")):
        raise FileExistsError("verify existing published data, or choose a fresh folder")
    work=stage/split
    work.mkdir(exist_ok=True,parents=True)
    inputs={"capture":sha(__file__),"workers":sha("experiments/capture.py"),
            "noise":sha("round2/capture.py"),"seed":SEEDS[split],"smoke":smoke}
    plans=list(design(split,smoke))
    seen={}
    with Store() as app:
        r=random.Random(SEEDS[split]+55)
        for _ in range(12):
            app.request("confirm",{},r,False)
        for i,plan in enumerate(plans):
            key=plan[0]
            path=work/(key+".json.gz")
            if path.exists():
                with gzip.open(path,"rt") as f:
                    row=json.load(f)
                if row["id"]!=key or row["inputs"]!=inputs or row["plan"]!=plan[3]["plan"]:
                    raise ValueError("inconsistent capture checkpoint")
            else:
                row=dict(acquire(app,plan),inputs=inputs)
                part=path.with_suffix(".partial")
                if part.exists():
                    raise ValueError("review an interrupted write before resuming "+key)
                with gzip.open(part,"xt",compresslevel=3) as f:
                    json.dump(row,f,separators=(",",":"))
                part.rename(path)
            seen[key]=(row["start"],row["end"],sha(path))
            if i%12==0:
                print(key,flush=True)
    if any(a[1]>b[0] for a,b in zip(list(seen.values()),list(seen.values())[1:])):
        raise ValueError("out of order")
    start_ns=min(x[0] for x in seen.values())
    part=work/"packed.partial"
    with part.open("xb") as f,gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0,compresslevel=5) as gz:
        for key,(start,end,sig) in seen.items():
            path=work/(key+".json.gz")
            if sha(path)!=sig:
                raise ValueError("capture drift")
            with gzip.open(path,"rt") as r:
                row=json.load(r)
            gz.write(canonical(dict(id=key,arms=row["arms"],start_ns=start,end_ns=end))+b"\n")
    dest=folder/(split+".jsonl.gz")
    part.rename(dest)
    labels=folder/(split+".labels.json")
    write(labels,{p[0]:p[3] for p in plans})
    meta=dict(**inputs,raw_sha256=sha(dest),labels_sha256=sha(labels),start_ns=start_ns,
              end_ns=max(x[1] for x in seen.values()),windows=len(seen),traces=N*len(seen)*len(ARMS))
    write(folder/(split+".capture.json"),meta)
    print(meta,flush=True)


def stream(split,folder=DATA):
    m=read(folder/(split+".capture.json"))
    src=folder/(split+".jsonl.gz")
    if sha(src)!=m["raw_sha256"]:
        raise ValueError("wrong telemetry")
    with gzip.open(src,"rt") as f:
        for line in f:
            yield json.loads(line)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=tuple(SEEDS))
    p.add_argument("--out",type=Path,default=DATA)
    p.add_argument("--stage",type=Path,default=Path(".work/relay3"))
    p.add_argument("--smoke",type=int,default=0)
    a=p.parse_args()
    capture(a.split,a.out,a.stage,a.smoke)
