"""Adapter to Zhu et al.'s actual, commit-pinned sampler and RCA modules.

Use an incident as one completed analysis window. We have no metric stream.
The labels, model, and intervention manifests never enter this adapter.
"""
import argparse
import hashlib
import importlib
import io
import os
from pathlib import Path
import sys
import tempfile
import urllib.request
import zipfile

from .io import read,sha,stream,write

LOCK=read(Path(__file__).with_name("unisage.lock.json"))
ROOT=Path(".work/unisage").resolve()
URL="https://codeload.github.com/zhouruixingzhu/UniSage_Sampling/zip/"+LOCK["commit"]


def install(archive=None):
    """Stage only the pin-verified Python modules needed by the OTLP adapter."""
    data = Path(archive).read_bytes() if archive else urllib.request.urlopen(URL,timeout=90).read()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name,checksum in LOCK["files"].items():
            payload=zf.read(f"UniSage_Sampling-{LOCK['commit']}/{name}")
            if hashlib.sha256(payload).hexdigest()!=checksum:
                raise ValueError("unexpected UniSage source bytes for "+name)
            p=ROOT/name
            p.parent.mkdir(exist_ok=True,parents=True)
            if p.exists():
                if sha(p)!=checksum:
                    raise ValueError("local source drift "+name)
            else:
                p.write_bytes(payload)


def modules():
    for file,digest in LOCK["files"].items():
        if not (ROOT/file).is_file() or sha(ROOT/file)!=digest:
            raise ValueError("run python -m experiments.unisage --install to fetch pinned code")
    sys.path.insert(0,str(ROOT))
    names=("sampling","AD.utils.data_utils","AD.trace.trace_ad","AD.log.log_ad","RCL.trace_rcl","RCL.log_rcl")
    result=[]
    for name in names:
        module=importlib.import_module(name)
        if not Path(module.__file__).resolve().is_relative_to(ROOT):
            raise RuntimeError("unexpected module path "+name)
        result.append(module)
    return result


def frames(obs,pd):
    from manyworlds.model import records
    spans,logs=[],[]
    for i,o in enumerate(obs):
        for name,s in records(o["traces"],"traces"):
            spans.append([s["traceId"],s["spanId"],s.get("parentSpanId","root"),name,s["name"],
                          (int(s["endTimeUnixNano"])-int(s["startTimeUnixNano"]))/1000,
                          int(s["startTimeUnixNano"])])
        for name,r in records(o["logs"],"logs"):
            msg=r["body"]["stringValue"]
            logs.append([r["traceId"],r["spanId"],name,name,r["severityText"],msg,msg,msg,
                         pd.Timestamp(int(r["timeUnixNano"]),unit="ns"),i])
    traces=pd.DataFrame(spans,columns=["TraceID","SpanID","ParentID","PodName","OperationName","Duration","StartTimeUnixNano"])
    log=pd.DataFrame(logs,columns=["TraceID","SpanID","ServiceName","Service","log_level","Body","log_temp","temp_id","Timestamp","seq"])
    return traces,log


class UniSage:
    """Full-stream analysis then original trace & log ranking and propagation."""
    def __init__(self,ref):
        import pandas as pd
        self.pd=pd
        self.scratch=Path(tempfile.mkdtemp(prefix="unisage-",dir=ROOT.parent))
        self.s,self.tools,self.ta,self.la,self.tr,self.lr=modules()
        os.environ["UNISAGE_RCA_ATTR"]="target"
        self.ref,self.logs=frames(ref,pd)
        self.ref_rate=self.ref.groupby(["PodName","OperationName"]).Duration.agg(MeanDuration="mean",StdDuration="std").fillna(0).reset_index()
        self.freq=self.s.count_log_templates(self.logs)
        self.normal=self.tools.TraceDurationCalculator._calculate_normal(self.ref.copy())
        self.L=self.tools.LogLevelCalculator
        lstats=[]
        for name,group in self.logs.groupby("ServiceName"):
            windows=[self.L._process_window(sub,name,sub.Timestamp.min()) for _,sub in group.groupby(group.seq//48)]
            lstats.append(self.L._compute_statistics(pd.concat(windows)))
        self.normal_logs=pd.concat(lstats,ignore_index=True)
        self.logrates=self.logs[self.logs.log_level=="ERROR"].groupby(["ServiceName","temp_id"]).size()/(2*len(ref)/48)

    def ranking(self,spans,logs,root):
        pd=self.pd
        T=self.tools.TraceDurationCalculator
        transformed=self.tools._apply_responsible_service(self.tools._apply_self_latency(spans))
        abnormal=T._process_window(transformed,pd.Timestamp(int(spans.StartTimeUnixNano.min()),unit="ns")).reset_index(drop=True)
        trace_d=self.ta.TraceDetector(root,(self.normal,abnormal))
        trace_d._detect_anomalies()
        obs_logs=pd.concat([self.L._process_window(g,n,g.Timestamp.min()) for n,g in logs.groupby("ServiceName")],ignore_index=True)
        log_d=self.la.LogDetector(root,(self.normal_logs,obs_logs))
        log_d._detect_anomalies()
        scores=[]
        if trace_d.system_anomalous:
            both=pd.merge(self.normal,abnormal,on=["PodName","OperationName"],suffixes=("_normal","_abnormal"))
            scores.append(self.tr.sort_and_filter_data(self.tr.calculate_changes(both)))
        if log_d.system_anomalous:
            # Upstream divides by time between first and last logs, undefined
            # for one event. Normalize each grouped count by the same two
            # logical minutes. The generator emits fixed templates, no Drain.
            subset=logs[logs.ServiceName.isin(log_d.anomalies)]
            events=self.lr.process_log_files([subset],root/"log_scores.csv")
            events["rate"]=events["ERROR"]/2
            events["base"]=[self.logrates.get((s,t),0) for s,t in zip(events.ServiceName,events["Template ID"])]
            events=events[(events.rate-events.base).round(3)>0].reset_index(drop=True)
            if len(events):
                events["anomaly_score"]=(events.rate-events.base)/(events.index+1)
                scores.append(events.groupby("ServiceName").anomaly_score.sum().reset_index().rename(columns={"ServiceName":"service_name"}))
        if not scores:
            return pd.DataFrame(columns=["service_name","CombinedScore"])
        ranking=pd.concat(scores,ignore_index=True).groupby("service_name",as_index=False).anomaly_score.sum()
        return ranking[ranking.anomaly_score.abs()>0].rename(columns={"anomaly_score":"CombinedScore"})

    def order(self,obs):
        pd=self.pd
        t,l=frames(obs,pd)
        # Upstream writes relative to cwd. Use a private scratch directory
        # for this serial adapter. Never chdir in a serving process.
        old=Path.cwd()
        try:
            os.chdir(self.scratch)
            phi=self.ranking(t,l,self.scratch)
        finally:
            os.chdir(old)
        stats=t.groupby(["TraceID","PodName","OperationName"]).Duration.agg(MeanDuration="mean",StdDuration="std").fillna(0).reset_index()
        s=self.s
        trace=s.combined_sampler(self.ref_rate.copy(),stats,self.ref.copy(),t,phi)
        log=s.compute_log_edgecase_sampling_prob(l,self.freq)
        log=s.compute_log_anomaly_sampling_prob(log,phi)
        log=s.combine_log_sampling_probabilities(log,method="product" if not phi.empty else "edge")
        if not phi.empty:
            trace,log=s.cross_modal_propagation(trace,log,guard=True,log_cap=.95,trace_percentile=.8,log_method="product")
        else:
            trace["CombinedSamplingProb"]=trace.EdgeCaseSamplingProb
        trace=s.apply_trace_composition_strategy(trace,method="product")
        trace=trace.sort_values(["CombinedSamplingProb","LatencyMaxZScore","TraceID"],ascending=[False,False,True])
        positions={v:i for i,v in enumerate(t.TraceID.unique())}
        indices=[positions[v] for v in trace.TraceID]
        if sorted(indices)!=list(range(len(obs))):
            raise ValueError("incomplete UniSage order")
        return indices,{"rca":phi.to_dict("records"),"logs":len(log),"fallback":bool(phi.empty)}


def benchmark(folder,split,output,maximum=None,start=0,step=1):
    import time
    from .io import sha
    t=time.perf_counter_ns()
    ref=next(stream(folder,"train"))[1]
    sampler=UniSage(ref)
    setup=time.perf_counter_ns()-t
    print("UniSage ready",setup/1e9,flush=True)
    output.mkdir(parents=True,exist_ok=True)
    for i,(key,obs) in enumerate(stream(folder,split)):
        if maximum and i>=maximum:
            break
        if i%step!=start:
            continue
        target=output/(key+".json")
        raw=read(folder/f"{split}.capture.json")["raw_sha256"]
        if target.exists():
            old=read(target)
            if old["input"]!=raw or old["pin"]!=LOCK["commit"] or old["adapter"]!=sha(__file__):
                raise ValueError("cached scores came from different inputs or adapter")
            continue
        t=time.perf_counter_ns()
        order,detail=sampler.order(obs)
        elapsed=time.perf_counter_ns()-t
        write(target,dict(order=order,ns=elapsed,setup_ns=setup,detail=detail,input=raw,
                          pin=LOCK["commit"],adapter=sha(__file__)))
        if (i-start)%(16*step)==0:
            print(key,elapsed/1e6,"ms",detail,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--install",action="store_true")
    ap.add_argument("--archive")
    ap.add_argument("--split",choices=["dev","test"])
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--out",type=Path,default=Path("results/unisage"))
    ap.add_argument("--max",type=int)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    args=ap.parse_args()
    if args.install:
        install(args.archive)
    if args.split:
        benchmark(args.data,args.split,args.out,args.max,args.start,args.step)
