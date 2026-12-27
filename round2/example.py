"""Publish the earliest correct unique pair and all of its deletion worlds."""
import argparse
import csv
from pathlib import Path

import check_v2
from check_archive import Verifier
from experiments.challenge import digest_scores, require
from experiments.io import labels, read, stream, write
from experiments.native import masks
from manyworlds.model import winner, wire_size
from manyworlds.otlp import write_requests
from manyworlds.v2.audit import audit
from manyworlds.v2.model import Model
from .challenge import DATA, WEIGHTS, RUN
from .native import Reference
from .smt import encode

OUT=Path("v2/examples")


def choose(receipts,truth):
    for i in range(len(truth)):
        key=f"test-{i:04d}"
        item=receipts(key)
        if (item["id"]==key and not item["singles"] and len(item["pairs"])==1 and
                item["proof"]["diagnosis"]==truth[key]["service"] and max(item["proof"]["scores"])>0):
            return item
    raise ValueError("no unique correct pair found")


def make(item,obs,truth,out):
    m=read(WEIGHTS)
    model=Model.from_dict(m)
    proof=item["proof"]
    require(audit(model,obs)==proof,"portable proof")
    check_v2.verify(m,obs,proof,2)
    receipt=item["receipt"]
    Verifier(m,obs,2).verify(receipt,minimum=True)
    selected=[obs[i] for i in receipt["kept"]]
    matrix,visits=Reference().worlds(m,obs)
    require(digest_scores(matrix)==item["full_sha256"],"fresh score digest")
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("use an empty example directory")
    out.mkdir(exist_ok=True,parents=True)
    write(out/"incident.json",obs)
    write(out/"proof.json",proof)
    write(out/"archive.json",selected)
    write(out/"receipt.json",receipt)
    write_requests(obs,out/"otlp")
    body,expected=encode(m,obs,item)
    (out/"replay.smt2").write_text(body)
    c=len(m["services"])
    pair=item["pairs"][0]
    show=[[],[pair[0]],[pair[1]],pair]
    results=[]
    with (out/"worlds.csv").open("x",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["remove_a","remove_b","diagnosis",*m["services"]])
        for j,d in enumerate(masks(len(obs))):
            scores=matrix[j*c:(j+1)*c]
            prediction=m["services"][winner(scores)]
            cut=[v+1 for v in d]
            writer.writerow(cut+[""]*(2-len(cut))+[prediction]+scores)
            if list(d) in show:
                results.append(dict(removed=cut,label=prediction,scores=scores))
    detail=dict(id=item["id"],truth=truth,services=m["services"],bytes=sum(map(wire_size,obs)),
                pair=[i+1 for i in pair],archive_bytes=receipt["bytes"],
                kept=[i+1 for i in receipt["kept"]],minimum_bytes=receipt["minimum_bytes"],
                full_sha256=item["full_sha256"],scores=results,solver=expected,visits=visits,
                single_flips=len(item["singles"]),pair_flips=len(item["pairs"]))
    write(out/"case.json",detail)
    print(detail,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--run",type=Path,default=RUN)
    ap.add_argument("--out",type=Path,default=OUT)
    a=ap.parse_args()
    y=labels(DATA,"test")
    item=choose(lambda key: read(a.run/"checks"/(key+".json")),y)
    obs=next(x for k,x in stream(DATA,"test") if k==item["id"])
    make(item,obs,y[item["id"]],a.out)
