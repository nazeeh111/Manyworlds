"""Diagnose, audit or retain one incident using the v2 model."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from ..model import load_json, winner
from ..otlp import assemble, requests, write_requests
from .archive import DEFAULT_NODES, DEFAULT_TERMS, retain
from .audit import DEFAULT_LIMIT, audit
from .model import Model


def main():
    ap=argparse.ArgumentParser(prog="python -m manyworlds.v2",description=__doc__)
    ap.add_argument("action",choices=["diagnose","audit","retain","otlp"])
    ap.add_argument("incident",type=Path,help="incident JSON, - for stdin, or OTLP trace requests in otlp mode")
    ap.add_argument("--weights",type=Path,default=Path("v2/weights/joint.json"))
    ap.add_argument("--budget",type=int,default=2)
    ap.add_argument("--limit",type=int,default=DEFAULT_LIMIT,help="maximum additional audit states")
    ap.add_argument("--nodes",type=int,default=DEFAULT_NODES,help="archive optimization limit")
    ap.add_argument("--terms",type=int,default=DEFAULT_TERMS,help="archive constraint limit")
    ap.add_argument("--bytes",type=int,help="hard archive cap, may lower the certified depth")
    ap.add_argument("--logs",type=Path,help="OTLP log requests, one JSON object per line")
    ap.add_argument("--receipt",type=Path,help="also write an independently checkable archive receipt")
    ap.add_argument("--out",type=Path,help="unused file path, or new directory for otlp")
    ns=ap.parse_args()
    if ns.action=="otlp" and (not ns.out or str(ns.incident)=="-"):
        ap.error("otlp requires a trace file and a new --out directory")
    if ns.action!="otlp" and ns.logs:
        ap.error("--logs requires otlp")
    if ns.action in ("diagnose","audit") and (ns.bytes is not None or ns.receipt):
        ap.error("archive options require retain or otlp")
    try:
        for path in (ns.out,ns.receipt):
            if path and path.exists():
                raise FileExistsError(str(path)+" exists")
        m=Model.read(ns.weights)
        if ns.action=="otlp":
            obs=assemble(requests(ns.incident),requests(ns.logs) if ns.logs else [])
        else:
            obs=load_json(sys.stdin.buffer.read() if str(ns.incident)=="-" else ns.incident.read_bytes())
        receipt=None
        if ns.action=="diagnose":
            ids,rows=m.encode(obs)
            scores=m.scores(rows)
            result=dict(diagnosis=m.services[winner(scores)],scores=dict(zip(m.services,scores)),traces=len(ids))
        elif ns.action=="audit":
            result=audit(m,obs,ns.budget,ns.limit)
        else:
            result,detail=retain(m,obs,ns.budget,ns.bytes,ns.nodes,ns.terms)
            if ns.receipt:
                from check_archive import Verifier
                if detail["certified_through"] is None:
                    raise ValueError("cap did not preserve even the undeleted diagnosis, no receipt available")
                v=Verifier(load_json(ns.weights.read_bytes()),obs,detail["certified_through"])
                kept=[i for i,tid in enumerate(v.ids) if tid in detail["trace_ids"]]
                receipt=v.make(kept,detail["optimal"])
                v.verify(receipt,detail["optimal"])
            if ns.action=="otlp":
                write_requests(result,ns.out)
                with (ns.out/"selection.json").open("x") as f:
                    json.dump(detail,f,indent=2)
                print(json.dumps(detail))
            else:
                print(json.dumps(detail),file=sys.stderr)
        if ns.action!="otlp":
            with ExitStack() as stack:
                out=stack.enter_context(ns.out.open("x")) if ns.out else sys.stdout
                json.dump(result,out,indent=2,allow_nan=False)
                out.write("\n")
        if receipt is not None:
            with ns.receipt.open("x") as f:
                json.dump(receipt,f,indent=2)
                f.write("\n")
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OSError,OverflowError,RecursionError) as exc:
        ap.exit(2,f"cannot process incident: {exc}\n")


if __name__=="__main__":
    main()
