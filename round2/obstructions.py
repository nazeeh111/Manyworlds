"""Optional post-trial minimum archive and proof generation in one search."""
import argparse
import ctypes as ct
import json
from pathlib import Path
from statistics import median
from time import thread_time_ns as cpu

from check_archive import PROFILE, Verifier
from checker import raw
from experiments.io import read, stream, write, sha
from experiments.native import I,P,build,typed
from manyworlds.model import digest, load_json, require, uint, wire_size
from manyworlds.v2.archive import indices, optimize
from manyworlds.v2.model import Model
from .native import parameters

U=ct.c_uint64
WORD=ct.POINTER(U)


class Search:
    def __init__(self):
        f=build("obstructions").mw_obstructions
        f.argtypes=[P,WORD,I,I,I,I,I,I,WORD]
        f.restype=I
        self.call=f

    def generate(self,model,rows,sizes,budget=2,limit=50000,reps=1):
        require(uint(limit,1000000) and limit and uint(budget,2),"unsupported work limit or budget")
        require(uint(reps,1000) and reps>0,"invalid repetition count")
        require(len(sizes)==len(rows) and all(uint(z,1<<44) and z for z in sizes),"invalid price vector")
        x,n,c,h,r=parameters(model,rows)
        costs=typed(U,sizes)
        buf=(U*(6+2*limit))()
        args=x,costs,n,c,h,r,budget,limit,buf
        times=[]
        for _ in range(reps):
            start=cpu()
            rc=self.call(*args)
            times.append(cpu()-start)
            if rc==0:
                return None
            require(rc==1 and buf[5]<=limit,"invalid native result")
        return dict(kept=indices(buf[0]),bytes=buf[1],obstructions=[list(buf[i:i+2]) for i in range(6,6+2*buf[5],2)],
                    nodes=buf[2],tests=buf[3],worlds=buf[4],cpu_ns=median(times))

    def checked(self,m,model,obs,budget=2,limit=50000,reps=1):
        # The portable checker re-encodes the original records from scratch
        # and establishes both feasibility and an independent lower bound.
        _,rows=model.encode(obs)
        sizes=list(map(wire_size,obs))
        result=self.generate(model,rows,sizes,budget,limit,reps)
        if result is None:
            return None,None
        proof=dict(format=PROFILE,model=digest(m),incident=digest(obs),budget=budget,minimum_bytes=True,
                   kept=result.pop("kept"),bytes=result.pop("bytes"),obstructions=result.pop("obstructions"))
        start=cpu()
        Verifier(m,obs,budget).verify(proof,minimum=True)
        result["check_ns"]=cpu()-start
        result["receipt_bytes"]=len(raw(proof))
        return proof,result


def compare(dest):
    from .records import archived,DEST,ensure
    from .challenge import DATA, WEIGHTS
    from .report import times
    m=read(WEIGHTS)
    model=Model.from_dict(m)
    search=Search()
    results=[]
    for j,((key,obs),record) in enumerate(zip(stream(DATA,"test"),archived(DEST,"checks"),strict=True)):
        ensure(key==record["id"],"incident order")
        # Both start with encoded rows and prices. Time the Python
        # selector alone and the entire native call including marshalling.
        _,rows=model.encode(obs)
        prices=[wire_size(o) for o in obs]
        start=cpu()
        selected,details=optimize(model,rows,prices)
        python_ns=cpu()-start
        ensure(details["optimal"] and selected==record["receipt"]["kept"],"stale comparison")
        start=cpu()
        single=search.generate(model,rows,prices)
        wrapper_ns=cpu()-start
        proof,info=search.checked(m,model,obs,reps=5)
        if proof is None:
            results.append(dict(id=key,status="unresolved"))
            continue
        ensure(proof["bytes"]==record["receipt"]["bytes"],"different optimum "+key)
        ensure(single is not None and all(proof[q]==single[q] for q in ("kept","bytes","obstructions")),
               "nondeterministic native proposal")
        results.append(dict(id=key,status="verified",same_subset=proof["kept"]==record["receipt"]["kept"],
                            price=proof["bytes"],edges=len(proof["obstructions"]),python_ns=python_ns,
                            wrapper_ns=wrapper_ns,**info))
        if j%48==0:
            print(key,results[-1],flush=True)
    valid=[r for r in results if r["status"]=="verified"]
    report=dict(verified=len(valid),unresolved=len(results)-len(valid),
                subset_changes=sum(not r["same_subset"] for r in valid),
                proof_bytes=sum(r["receipt_bytes"] for r in valid),obstructions=sum(r["edges"] for r in valid),
                native_us=times(r["cpu_ns"] for r in valid),checker_us=times(r["check_ns"] for r in valid),
                wrapped_us=times(r["wrapper_ns"] for r in valid),portable_us=times(r["python_ns"] for r in valid),
                model=sha(WEIGHTS),source=sha("experiments/obstructions.cpp"))
    write(dest,dict(report=report,cases=results))
    print(report,flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("incident",type=Path,nargs="?")
    ap.add_argument("--weights",type=Path,default=Path("v2/weights/joint.json"))
    ap.add_argument("--budget",type=int,default=2)
    ap.add_argument("--limit",type=int,default=50000)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--compare",action="store_true")
    ns=ap.parse_args()
    if ns.out.exists() or (ns.incident is None)==(not ns.compare):
        ap.error("choose one of incident or --compare and use a fresh output")
    if ns.compare:
        compare(ns.out)
        return
    m=load_json(ns.weights.read_bytes())
    obs=load_json(ns.incident.read_bytes())
    try:
        proof,stats=Search().checked(m,Model.from_dict(m),obs,ns.budget,ns.limit)
        if proof is None:
            ap.exit(3,"unresolved: search limit reached, no archive written\n")
        ns.out.mkdir(parents=True,exist_ok=False)
        write(ns.out/"receipt.json",proof)
        write(ns.out/"archive.json",[obs[i] for i in proof["kept"]])
        print(json.dumps(dict(verified=True,bytes=proof["bytes"],**stats)))
    except (OSError,TypeError,KeyError,ValueError,IndexError,AttributeError) as err:
        ap.exit(2,"cannot certify: "+str(err)+"\n")


if __name__=="__main__":
    main()
