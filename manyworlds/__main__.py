import argparse
import json
from pathlib import Path
import sys
from .model import Model, load_json, scores, winner
from .audit import audit, DEFAULT_LIMIT
from .retention import retain


def main():
    ap=argparse.ArgumentParser(prog="python -m manyworlds")
    ap.add_argument("action",choices=["diagnose","audit","retain"])
    ap.add_argument("incident",help="JSON list of trace + log observations, or - for stdin")
    ap.add_argument("--weights",default="weights/joint.json")
    ap.add_argument("--budget",type=int,default=2)
    ap.add_argument("--limit",type=int,default=DEFAULT_LIMIT,help="DP transition reservation limit")
    ap.add_argument("--bytes",type=int,help="optional incident byte ceiling for retention")
    ap.add_argument("--all-scores",action="store_true",help="retain even noncompetitive service scores")
    ap.add_argument("--out",type=Path,help="new output file (default stdout)")
    ns=ap.parse_args()
    try:
        model=Model.read(ns.weights)
        x=load_json(sys.stdin.buffer.read() if ns.incident=="-" else Path(ns.incident).read_bytes())
        if ns.action=="audit":
            result=audit(model,x,ns.budget,ns.limit)
        elif ns.action=="retain":
            result,detail=retain(model,x,ns.budget,ns.bytes,ns.all_scores)
            print(json.dumps(detail),file=sys.stderr)
        else:
            ids,v=model.encode(x)
            vals=scores(v,model.rank,len(model.services))
            result={"diagnosis":model.services[winner(vals)],"scores":dict(zip(model.services,vals)),"observations":len(ids)}
        text=json.dumps(result,indent=2,allow_nan=False)+"\n"
        if ns.out:
            with ns.out.open("x") as f:
                f.write(text)
        else:
            sys.stdout.write(text)
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OSError,OverflowError) as e:
        ap.exit(2,f"invalid input: {e}\n")


if __name__=="__main__":
    main()
