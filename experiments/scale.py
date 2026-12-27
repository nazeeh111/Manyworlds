"""Work curves on real votes from larger groups. No labels or accuracy claims."""
import argparse
from pathlib import Path
import statistics
from manyworlds.audit import solve
from manyworlds.model import Model
from .io import stream,write
from .native import Kernel,MODES,count


def scale():
    kernel=Kernel()
    model=Model.read("weights/joint.json")
    nclass=len(model.services)
    # Same initial 8 starting incidents at each size. The extra windows can
    # contain different faults, so these rows are for kernel scaling only.
    rows=[]
    for i,(_,obs) in enumerate(stream("data","test")):
        rows.extend(model.encode(obs)[1])
        if i==38:
            break
    results=[]
    for n,reps in ((48,200),(192,60),(768,8),(1536,3)):
        times=[]
        for offset in range(0,48*8,48):
            values=rows[offset:offset+n]
            if len(values)!=n:
                raise ValueError("missing telemetry")
            sol=solve(values,model.rank,nclass,2)
            answer=len(sol["removed"]) or 3
            measurements=kernel.time(values,nclass,model.rank,answer,reps=reps,rounds=7)
            times.append(dict(offset=offset,depth=answer if answer<3 else None,ns=measurements))
        med={mode:round(statistics.median(t["ns"][mode] for t in times)/1000,3) for mode in MODES}
        results.append(dict(trace_count=n,repetitions=reps,worlds=count(n),us=med,windows=times))
        print(n,count(n),med,flush=True)
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path("results/scale.json"))
    write(parser.parse_args().out,scale())
