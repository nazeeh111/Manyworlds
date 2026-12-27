"""Extract an exact later input, both proofs, archive and selector decisions."""
import argparse
from pathlib import Path

from experiments.io import stream, labels, write
from manyworlds.otlp import write_requests
from .challenge import DATA
from .records import archived, DEST, ids


def get(group,key):
    return next(q for q in archived(DEST,group) if q["id"]==key)


def extract(key,out):
    if key not in ids():
        raise ValueError("expected test-0000 through test-0767")
    if out.exists():
        raise FileExistsError("choose an unused output directory")
    obs=next(x for k,x in stream(DATA,"test") if k==key)
    q=get("checks",key)
    trial=get("trials",key)
    receipt=q["receipt"]
    selected=[obs[j] for j in receipt["kept"]]
    out.mkdir(parents=True,exist_ok=False)
    for name,value in [("incident",obs),("proof",q["proof"]),("proof4",q["proof4"]),
                       ("archive",selected),("receipt",receipt),("trial",trial),("truth",labels(DATA,"test")[key])]:
        write(out/(name+".json"),value)
    write_requests(obs,out/"otlp")
    print(key,q["proof"]["diagnosis"],q["proof"]["status"],receipt["bytes"],"bytes",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("key")
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    extract(args.key,args.out)
