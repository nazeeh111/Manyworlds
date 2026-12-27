"""Select the prespecified example. Re-run *every* state with the scalar checker."""
import csv
from pathlib import Path

import checker
from manyworlds.audit import audit
from manyworlds.model import Model
from manyworlds.retention import retain
from .io import labels,read,stream,write
from .native import masks,typed,I
from .challenge import digest_scores


def emit(folder=Path(".work/runs/checks"),out=Path("examples")):
    m=read("weights/joint.json")
    deployed=Model.read("weights/joint.json")
    y=labels("data","test")
    out.mkdir(exist_ok=True)
    choice=None
    for key,x in stream("data","test"):
        row=read(folder/(key+".json"))
        if not row["single_flips"] and len(row["pair_flips"])==1 and row["proof"]["diagnosis"]==y[key]["service"]:
            choice=key
            break
    if not choice:
        raise AssertionError("no correct unique-pair example")
    print("first unique correct case",key,flush=True)
    cert=audit(deployed,x,2)
    if cert!=row["proof"]:
        raise AssertionError("proof mismatch")
    stable=audit(deployed,x,1)
    checker.verify(m,x,cert,2)
    checker.verify(m,x,stable,1)
    retained,info=retain(deployed,x,2)
    all_scores=[]
    flips=[]
    with (out/"worlds.csv").open("w",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["trace_a","trace_b",*m["services"],"diagnosis"])
        for mask in masks(len(x)):
            scores=checker.fresh(m,[o for i,o in enumerate(x) if i not in mask])
            pred=m["services"][scores.index(max(scores))]
            if pred!=cert["diagnosis"]:
                flips.append(list(mask))
            writer.writerow([*[i+1 for i in mask],*([""]*(2-len(mask))),*scores,pred])
            all_scores.extend(scores)
    matrix=digest_scores(typed(I,all_scores))
    if matrix!=row["fresh_matrix_sha256"] or flips!=row["pair_flips"]:
        raise AssertionError("scalar replay mismatch")
    write(out/"incident.json",x)
    write(out/"flip.json",cert)
    write(out/"stable.json",stable)
    write(out/"retained.json",retained)
    write(out/"example.json",{"incident":key,"truth":y[key],"positions_one_based":[j+1 for j in flips[0]],
          "fresh_matrix_sha256":matrix,"worlds_checked":len(all_scores)//len(m["services"]),"retention":info})
    print("all scores match native oracle",matrix,flush=True)


if __name__=="__main__":
    emit()
