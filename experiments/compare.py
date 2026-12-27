"""Compare reproduced semantic results, omitting environment-dependent timings."""
import argparse
from pathlib import Path
from .receipts import archived


def comparable(value):
    if isinstance(value,dict):
        return {k:comparable(v) for k,v in value.items() if not k.endswith("_ns") and k not in ("ns","unisage")}
    if isinstance(value,list):
        return [comparable(x) for x in value]
    return value


def contrast(a,b,kind):
    for i,(x,y) in enumerate(zip(archived(a,kind),archived(b,kind),strict=True)):
        if x["id"]!=y["id"] or x["id"]!=f"test-{i:04d}":
            raise AssertionError("misaligned incidents")
        if kind=="unisage":
            if x["order"]!=y["order"] or x["pin"]!=y["pin"] or x["input"]!=y["input"]:
                raise AssertionError("order mismatch "+x["id"])
        elif comparable(x)!=comparable(y):
            raise AssertionError("semantic result differs "+x["id"])
    if i!=383:
        raise AssertionError("case count")
    print("384",kind,"matched")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("kind",choices=["checks","cases","unisage"])
    ap.add_argument("--reference",type=Path,default=Path("results"))
    ap.add_argument("--rebuilt",type=Path,default=Path(".work/rebuilt"))
    args=ap.parse_args()
    contrast(args.reference,args.rebuilt,args.kind)
