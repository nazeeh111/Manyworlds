"""Offline incident boundary for OTLP/HTTP JSON requests, one request per line.

An incident is already complete at input. Reassemble trace IDs across batches,
keep all their spans and linked logs, then re-export separate OTLP requests.
"""
import argparse
from pathlib import Path
import sys

from .model import Model,Invalid,canonical,load_json
from .retention import retain


def requests(path):
    with Path(path).open("rb") as stream:
        for n,line in enumerate(stream,1):
            if line.strip():
                try:
                    yield load_json(line)
                except ValueError as error:
                    raise Invalid(f"{path} line {n}: {error}") from error


def by_trace(payload,kind):
    """Preserve scope and resource metadata without inheriting other traces."""
    outer="resource"+kind
    inner="scope"+kind
    name="spans" if kind=="Spans" else "logRecords"
    if set(payload)!={outer}:
        raise Invalid("expected one OTLP request containing "+outer)
    grouped={}
    for resource in payload[outer]:
        scopes={}
        for scope in resource[inner]:
            groups={}
            for record in scope[name]:
                tid=record.get("traceId")
                if not tid:
                    raise Invalid("unlinked record. Keep the input and handle it separately")
                groups.setdefault(tid,[]).append(record)
            for tid,values in groups.items():
                scopes.setdefault(tid,[]).append({**scope,name:values})
        for tid,items in scopes.items():
            grouped.setdefault(tid,[]).append({**resource,inner:items})
    return grouped


def assemble(traces,logs):
    units={}
    for obj in traces:
        for tid,items in by_trace(obj,"Spans").items():
            unit=units.setdefault(tid,{"traces":{"resourceSpans":[]},"logs":{"resourceLogs":[]}})
            unit["traces"]["resourceSpans"].extend(items)
    for obj in logs:
        for tid,items in by_trace(obj,"Logs").items():
            if tid not in units:
                raise Invalid("log without trace in incident. Keep original stream")
            units[tid]["logs"]["resourceLogs"].extend(items)
    if not units:
        raise Invalid("no complete trace observations")
    return list(units.values())


def write_requests(obs,folder):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=False)
    for stream in ("traces","logs"):
        with (folder/(stream+".jsonl")).open("xb") as output:
            for o in obs:
                output.write(canonical(o[stream])+b"\n")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--traces",type=Path,required=True)
    parser.add_argument("--logs",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--weights",type=Path,default=Path("weights/joint.json"))
    parser.add_argument("--budget",type=int,default=2)
    parser.add_argument("--bytes",type=int)
    parser.add_argument("--all-scores",action="store_true")
    args=parser.parse_args()
    try:
        model=Model.read(args.weights)
        data=assemble(requests(args.traces),requests(args.logs) if args.logs else [])
        kept,detail=retain(model,data,args.budget,args.bytes,args.all_scores)
        write_requests(kept,args.out)
        with (args.out/"selection.json").open("xb") as f:
            f.write(canonical(detail)+b"\n")
        print(canonical(detail).decode())
    except (OSError,TypeError,KeyError,IndexError,ValueError,AttributeError) as exc:
        parser.exit(2,f"retention failed: {exc}\n")


if __name__=="__main__":
    main()
