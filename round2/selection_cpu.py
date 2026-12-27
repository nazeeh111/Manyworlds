"""A fixed, evenly-spaced 24-case CPU check of sampling and replay cost.

This is supplemental. All rankings must agree exactly with the original
768-window run. Use the UniSage environment with numerical threads set to one.
"""
import argparse
from itertools import islice
from pathlib import Path
from time import thread_time_ns as cpu
from unittest.mock import patch

from experiments.io import read, stream, write
from experiments.unisage import UniSage
from manyworlds.v2.audit import solve
from manyworlds.v2.model import Model
from .challenge import DATA, WEIGHTS
from .policies import select
from .records import archived, DEST, ensure
from .report import times


def run(path):
    model=Model.read(WEIGHTS)
    rule=read("v2/otel/rule.json")
    ref=next(stream("data","train"))[1]
    start=cpu()
    sampler=UniSage(ref)
    setup=cpu()-start
    rows=[]
    view=("full","head20","collector","archive","mw_20","uniform_20","tail_20","unisage_20")
    # Each stratum is a multiple of 32. Take the middle incident of each
    # consecutive block, including nine ordinary and nine shifted windows.
    pairs=zip(stream(DATA,"test"),archived(DEST,"sage"),archived(DEST,"trials"),strict=True)
    for (key,obs),saved,trial in islice(pairs,16,None,32):
        start=cpu()
        ranking,detail=sampler.order(obs)
        t=cpu()-start
        ensure(saved["order"]==ranking and saved["id"]==key==trial["id"],"changed UniSage ranking")
        verdicts={}
        with patch("round2.policies.clock",cpu):
            for name,keep,cost,_,_ in select(model,obs,rule,{"order":ranking,"ns":t}):
                if name not in view:
                    continue
                expected=trial["methods"][name]
                ensure(keep==expected["keep"],"changed selection "+key)
                tic=cpu()
                _,ballots=model.encode([obs[j] for j in keep])
                encoded=cpu()-tic
                tic=cpu()
                result=solve(model,ballots)
                proof=cpu()-tic
                ensure(result["scores"]==expected["scores"] and
                       result["certified_through"]+1==expected["depth"],"changed inference "+key)
                verdicts[name]=dict(select=cost,encode=encoded,solve=proof,replay=encoded+proof,
                                    total=cost+encoded+proof)
        rows.append(dict(id=key,measurements_ns=verdicts))
        print(key,t/1e6,"CPU ms for ranking",flush=True)
    ensure(len(rows)==24,"incomplete supplemental comparison")
    report={k:{f:times(r["measurements_ns"][k][f] for r in rows)
               for f in ("select","encode","solve","replay","total")} for k in view}
    write(path,dict(windows=24,setup_ns=setup,rows=rows,summary_us=report))
    print(report["archive"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path(".work/v2-cost.json"))
    args=ap.parse_args()
    run(args.out)
