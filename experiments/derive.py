"""Distill the model's smallest failure sets into one Collector rule on train."""
import argparse
from bisect import bisect_right
from pathlib import Path

from manyworlds.model import Model,parse,wire_size,winner
from .io import labels,stream,write
from .native import Kernel,masks


def config(rule):
    conditions="\n".join(
        f"""            - 'resource.attributes["service.name"] == "{s}" and (span.end_time_unix_nano - span.start_time_unix_nano) >= {ns}'"""
        for s,ns in sorted(rule["latency_ns"].items()))
    return f"""# File replay for otelcol-contrib v0.167.0. Run in an isolated directory.
# Supply traces.jsonl and logs.jsonl, one OTLP request per line.
# Retain only the linked logs of surviving traces using experiments.collector.
receivers:
  otlp_json_file/traces:
    include: [./traces.jsonl]
    start_at: beginning
  otlp_json_file/logs:
    include: [./logs.jsonl]
    start_at: beginning
processors:
  tail_sampling/manyworlds:
    decision_wait: 1s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: sensitive-duration
        type: ottl_condition
        ottl_condition:
          error_mode: propagate
          span:
{conditions}
exporters:
  file/selected:
    path: ./selected.jsonl
    flush_interval: 250ms
  file/logs:
    path: ./staged-logs.jsonl
    flush_interval: 250ms
service:
  telemetry:
    metrics:
      level: none
  pipelines:
    traces:
      receivers: [otlp_json_file/traces]
      processors: [tail_sampling/manyworlds]
      exporters: [file/selected]
    logs:
      receivers: [otlp_json_file/logs]
      exporters: [file/logs]
"""


def derive(folder,model_path,out):
    model=Model.read(model_path)
    truth=labels(folder,"train")
    c=len(model.services)
    engine=Kernel()
    hist=[[0,0,0] for _ in range(25)]
    vulnerable=0
    for key,obs in stream(folder,"train"):
        if key=="reference":
            continue
        _,v=model.encode(obs)
        z=engine.worlds(v,c,model.rank)
        pred=winner(z[:c])
        support=set()
        if model.services[pred]==truth[key]["service"]:
            for j,rem in enumerate(masks(len(v))):
                if len(rem)==2 and j==1+len(v) and support:
                    break
                if winner(z[j*c:(j+1)*c])!=pred:
                    support.update(rem)
        vulnerable+=bool(support)
        for i,o in enumerate(obs):
            _,sp,_=parse(o)
            # All ERROR traces are mandatory, even without a model witness.
            level=24 if any(e for s,d,e in sp) else max(
                (bisect_right(model.cuts[s],d) for s,d,_ in sp if s in model.cuts),default=0)
            hist[level][0]+=1
            hist[level][1]+=i in support
            hist[level][2]+=wire_size(o)
    total=sum(a[2] for a in hist)
    positives=sum(a[1] for a in hist)
    curve=[]
    for cutoff in range(1,25):
        kept,hits,b=map(sum,zip(*hist[cutoff:]))
        curve.append(dict(bin=cutoff,traces=kept,critical=hits,bytes=b,
                          F2=5*hits/max(1,4*positives+kept)))
    feasible=[option for option in curve if option["bytes"]*5<=total]
    if not feasible or not positives:
        raise RuntimeError("no feasible witness distillation under the training budget")
    best=max(feasible,key=lambda x:(x["F2"],-x["bytes"]))
    thresholds={s:(model.cuts[s][best["bin"]-1] if best["bin"]<=23 else 2**63-1) for s in model.services}
    policy={"model":model.fingerprint,"latency_ns":thresholds,"retain_errors":True,
            "training":{"critical_traces":positives,"vulnerable_incidents":vulnerable,"bytes":total,
                        "selected":best,"curve":curve}}
    write(out/"rule.json",policy)
    (out/"collector.yaml").write_text(config(policy))
    print({"winner":best,"positives":positives,"total_bytes":total,"thresholds":thresholds})


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--weights",type=Path,default=Path("weights/joint.json"))
    ap.add_argument("--out",type=Path,default=Path("otel"))
    ns=ap.parse_args()
    derive(ns.data,ns.weights,ns.out)
