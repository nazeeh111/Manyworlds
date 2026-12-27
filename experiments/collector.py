"""Exercise the real Collector offline. Fail on missing, partial or extra traces."""
import argparse
from collections import Counter
import itertools
import json
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from manyworlds.model import canonical,records,parse
from manyworlds.retention import static_keep
from .io import read,stream,write,sha


def emitted(path,signal_name):
    if not path.exists():
        return []
    out=[]
    for line in path.read_bytes().splitlines():
        data=json.loads(line)
        for s,r in records(data,signal_name):
            out.append((s,r["traceId"],r["spanId"]))
    return out


def replay(binary,cfg,rule,obs,out,timeout=180):
    root=Path(".work").resolve()
    root.mkdir(exist_ok=True)
    scratch=Path(tempfile.mkdtemp(prefix="collector-",dir=root))
    expected=[]
    all_logs=[]
    for o in obs:
        ids=[(s,r["traceId"],r["spanId"]) for s,r in records(o["traces"],"traces")]
        if static_keep(o,rule):
            expected+=ids
        all_logs.extend((s,r["traceId"],r["spanId"]) for s,r in records(o["logs"],"logs"))
    for key in ("traces","logs"):
        with (scratch/(key+".jsonl")).open("wb") as f:
            for o in obs:
                f.write(canonical(o[key])+b"\n")
    cmd=[str(binary.resolve()),"--config",str(cfg.resolve())]
    version=subprocess.check_output([cmd[0],"--version"],text=True).strip()
    subprocess.run([cmd[0],"validate",*cmd[1:]],cwd=scratch,check=True)
    print(version,scratch,flush=True)
    log=scratch/"collector.log"
    with log.open("w") as f:
        p=subprocess.Popen(cmd,cwd=scratch,stdout=f,stderr=subprocess.STDOUT)
        try:
            start=time.monotonic()
            while time.monotonic()-start<timeout:
                if p.poll() is not None:
                    raise RuntimeError(log.read_text()[-2000:])
                if (scratch/"selected.jsonl").exists() and (scratch/"staged-logs.jsonl").exists():
                    try:
                        a=emitted(scratch/"selected.jsonl","traces")
                        b=emitted(scratch/"staged-logs.jsonl","logs")
                    except json.JSONDecodeError:
                        continue
                    if len(a)>=len(expected) and len(b)>=len(all_logs):
                        break
                time.sleep(.5)
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
            p.wait(timeout=60)
    if p.returncode:
        raise RuntimeError(log.read_text()[-2000:])
    actual=emitted(scratch/"selected.jsonl","traces")
    seen_logs=emitted(scratch/"staged-logs.jsonl","logs")
    if Counter(actual)!=Counter(expected) or Counter(seen_logs)!=Counter(all_logs):
        raise AssertionError((len(expected),len(actual),len(all_logs),len(seen_logs),log.read_text()[-1600:]))
    selected={t for _,t,_ in actual}
    # Write trace-linked logs in the original encoding. Reject any ID not
    # received by the logs pipeline. Staged files are transient replay data.
    with (scratch/"selected-logs.jsonl").open("wb") as f:
        for o in obs:
            if parse(o)[0] in selected:
                f.write(canonical(o["logs"])+b"\n")
    joined=emitted(scratch/"selected-logs.jsonl","logs")
    if Counter(joined)!=Counter(row for row in seen_logs if row[1] in selected):
        raise AssertionError("incorrect log join")
    result=dict(collector=version,config_sha256=sha(cfg),observations=len(obs),
                traces=len(selected),spans=len(actual),logs=len(joined),staged=len(seen_logs),
                mismatches=0,selected_ids=sorted(selected))
    write(out,result)
    print({k:v for k,v in result.items() if k!="selected_ids"})


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=Path)
    ap.add_argument("--config",type=Path,default=Path("otel/collector.yaml"))
    ap.add_argument("--rule",type=Path,default=Path("otel/rule.json"))
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--split",choices=["dev","test"],default="dev")
    ap.add_argument("--count",type=int,default=4)
    ap.add_argument("--out",type=Path,default=Path("results/collector.json"))
    args=ap.parse_args()
    rows=[o for k,obs in itertools.islice(stream(args.data,args.split),args.count) for o in obs]
    replay(args.binary,args.config,read(args.rule),rows,args.out)
