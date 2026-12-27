"""A little store with six long-lived workers and one synchronous IPC gateway.

The capture is intentionally separate from the diagnostic package. Switches on
the private control pipe never enter span names, log bodies, attributes or IDs.
"""
import argparse
import bisect
import gzip
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import time
import zlib

SERVICES = ("basket", "catalog", "charge", "dispatch", "quote", "stock")
ROUTES = {
    "browse": ("catalog", "quote", "stock"),
    "reserve": ("catalog", "stock", "basket", "quote"),
    "confirm": ("basket", "stock", "quote", "charge", "dispatch"),
    "return": ("dispatch", "charge", "stock"),
    "express": ("basket", "charge", "dispatch", "catalog"),
    "estimate": ("quote", "dispatch", "catalog"),
}
KINDS = ("wait", "compute", "reject", "retry")
N = 48
COUNTS = {"train": 720, "dev": 144, "test": 384}
SEEDS = {"train": 4017, "dev": 7201, "test": 10937}


def service(role):
    # Independent process and in-memory inventory. No outbound connections.
    conn = sqlite3.connect(":memory:")
    conn.execute("create table items(sku integer primary key, price integer, qty integer)")
    conn.executemany("insert into items values(?,?,?)", ((i, 12*i+103, (i*7)%41) for i in range(512)))
    keys = list(range(512))
    def handle(sku, units):
        if role == "stock":
            return sum(conn.execute("select qty from items where sku between ? and ?", (sku, sku+units)).fetchone())
        if role == "catalog":
            return sum(keys[bisect.bisect_left(keys, sku):sku+units])
        if role == "quote":
            return sum((i*sku+3) % 17 for i in range(units*7))
        if role == "basket":
            return sum(json.loads(json.dumps([sku+i for i in range(units)])))
        if role == "charge":
            return conn.execute("select sum(price) from items where sku>=? and sku<?", (sku,sku+units)).fetchone()[0]
        return len(zlib.compress((str(sku)+";").encode()*units*10))

    print("ready", flush=True)
    for line in sys.stdin:
        sku, units, mode, amount = json.loads(line)
        t = time.time_ns()
        status, message = 1, ""
        try:
            if mode in ("wait", "retry"):
                time.sleep(amount / 1e6)
            if mode == "compute":
                sum(((i+sku) * 73) % 719 for i in range(amount*21))
            if mode == "scan":  # test-only shift, an actual database workload
                conn.execute("select sum(a.price*b.qty) from items a,items b where b.sku<?", (amount//25+2,)).fetchone()
            if mode == "reject":
                raise ValueError("request unavailable")
            if mode == "retry":
                handle(sku, units)
                message = "retry completed"
            value = handle(sku, units)
            if value is None:
                raise ValueError("request unavailable")
        except ValueError:
            status, message, value = 2, "request unavailable", None
        end = max(t + 1, time.time_ns())
        print(json.dumps([t, end, status, message, value]), flush=True)


def resource(name, kind, payload):
    return {"resource": {"attributes": [{"key":"service.name", "value":{"stringValue":name}}]},
            "scope"+kind: [{"scope":{"name":"relay.store"}, ("spans" if kind=="Spans" else "logRecords"): [payload]}]}


def emit(tid, sid, parent, name, operation, start, end, status, message, spans, logs):
    sp = {"traceId":tid, "spanId":sid, "name":operation, "kind":2,
          "startTimeUnixNano":str(start), "endTimeUnixNano":str(end), "status":{"code":status}}
    if parent:
        sp["parentSpanId"] = parent
    spans.append(resource(name, "Spans", sp))
    if message:
        sev = 17 if status==2 else (13 if message=="retry completed" else 9)
        record = {"timeUnixNano":str(end), "traceId":tid, "spanId":sid,
                  "severityNumber":sev, "severityText":{9:"INFO",13:"WARN",17:"ERROR"}[sev],
                  "body":{"stringValue":message}}
        logs.append(resource(name, "Logs", record))


class Store:
    def __enter__(self):
        self.procs = {}
        try:
            for name in SERVICES:
                p = self.procs[name] = subprocess.Popen(
                    [sys.executable, "-B", __file__, "--worker", name],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                if p.stdout.readline().strip() != "ready":
                    raise RuntimeError("could not start "+name)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *exc):
        for p in self.procs.values():
            p.stdin.close()
            p.wait(timeout=10)
            p.stdout.close()
            if p.returncode and not exc:
                raise RuntimeError("service exited with "+str(p.returncode))

    def request(self, route, tasks, rng, shift):
        spans, logs = [], []
        # IDs have an independent source and are never classification features.
        tid, root = os.urandom(16).hex(), os.urandom(8).hex()
        sku, units = rng.randrange(512), rng.randint(1, 30 if shift else 15)
        start = time.time_ns()
        failures = 0
        for name in ROUTES[route]:
            mode, us = tasks.get(name, ("ok", 0))
            p = self.procs[name]
            p.stdin.write(json.dumps([sku, units, mode, us])+"\n")
            p.stdin.flush()
            t, end, status, message, value = json.loads(p.stdout.readline())
            failures += status == 2
            emit(tid, os.urandom(8).hex(), root, name, "serve", t, end, status, message, spans, logs)
        emit(tid, root, None, "gateway", route, start, time.time_ns(), 2 if failures else 1,
             "operation failed" if failures else "request complete", spans, logs)
        return {"traces":{"resourceSpans":spans}, "logs":{"resourceLogs":logs}}


def schedule(rng, n, target, kind, shift):
    # Routes are drawn before the injection positions. Every injected service
    # must be called. No route, request ID or timestamp is assigned from its label.
    paths = rng.choices(list(ROUTES), weights=([2,2,2,2,2,5] if shift else [4,3,4,2,2,1]), k=n)
    actions = [{} for _ in paths]
    effect = []
    if target:
        possible = [i for i,p in enumerate(paths) if target in ROUTES[p]]
        count = min(len(possible), rng.choice([3,4,5,6,8,10,12] if not shift else [2,3,4,5,6,7,9]))
        if count < 2:
            raise RuntimeError("not enough calls for an injection")
        # A mixture of spread-out and clustered manifestations.
        if rng.random()<0.35:
            start = rng.randrange(len(possible)-count+1)
            effect = possible[start:start+count]
        else:
            effect = sorted(rng.sample(possible, count))
        strength = rng.choice([240, 410, 630, 950])
        for i in effect:
            actions[i][target] = (kind, rng.randint(strength//2, strength*3//2))
    # Unrelated slow calls, recovered retries and errors have the same observable
    # signatures. They can coincide with a real fault. No unique fault tokens.
    for i, route in enumerate(paths):
        for name in ROUTES[route]:
            if rng.random() < (0.052 if shift else 0.035) and name not in actions[i]:
                actions[i][name] = (rng.choice(KINDS), rng.randint(70, 880))
    return paths, actions, effect


def capture(split, folder, count, seed):
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    for ext in ("jsonl.gz", "labels.json", "capture.json"):
        if (folder / f"{split}.{ext}").exists():
            raise FileExistsError("use a new output folder for a fresh capture")
    if split == "test" and not (folder/"freeze.json").exists():
        raise ValueError("freeze the selected weights and evaluation plan before test capture")
    meta = {"split":split, "seed":seed, "count":count, "start_ns":time.time_ns(),
            "observations":N, "generator":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    labels = {}
    tmp = folder / f"{split}.jsonl.gz.partial"
    with Store() as app, tmp.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", compresslevel=5, mtime=0) as out:
        for _ in range(12):
            app.request("confirm",{},rng,False)
        deck = []
        for j in range(-int(split=="train"), count):
            if not deck:
                deck = [(s,k) for s in SERVICES for k in KINDS]
                rng.shuffle(deck)
            shift = split == "test" and j >= count//2
            if j < 0:
                target, kind, key = None, None, "reference"
            else:
                target, kind = deck.pop()
                key = f"{split}-{j:04d}"
            if shift and kind=="compute":
                kind = "scan"
            paths, actions, effect = schedule(rng, (N if target else 384), target, kind, shift)
            rows = [app.request(route, task, rng, shift) for route,task in zip(paths,actions)]
            out.write((json.dumps({"id":key, "observations":rows},separators=(",",":"))+"\n").encode())
            if target:
                labels[key] = {"service":target, "type":kind, "shift":shift, "injected_indices":effect}
            if (j+1)%48==0:
                print(split, j+1, "incidents", flush=True)
    meta["end_ns"] = time.time_ns()
    meta["raw_sha256"] = hashlib.sha256(tmp.read_bytes()).hexdigest()
    tmp.rename(folder / f"{split}.jsonl.gz")
    label_file = folder/f"{split}.labels.json"
    label_file.write_text(json.dumps(labels, sort_keys=True, indent=1)+"\n")
    meta["labels_sha256"] = hashlib.sha256(label_file.read_bytes()).hexdigest()
    (folder/f"{split}.capture.json").write_text(json.dumps(meta, indent=2)+"\n")
    print(meta, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", choices=SERVICES)
    ap.add_argument("--split", choices=COUNTS)
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--count", type=int, help="small smoke runs only")
    args = ap.parse_args()
    if args.worker:
        service(args.worker)
    elif args.split:
        capture(args.split, args.out, args.count or COUNTS[args.split], SEEDS[args.split])
    else:
        ap.error("supply --split train, dev or test")
