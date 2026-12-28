"""Triage calibration on the development slice of the first arm triplets."""
import argparse
from pathlib import Path
from experiments.io import sha,write
from manyworlds.model import require
from manyworlds.v3 import Model,label,spectrum
from manyworlds.v3.gate import NAMES,values,vector
from round3.calibrate import fit
from .learn import ROOT,fitting

WEIGHTS=ROOT/"weights/deployed.json"
GATE=ROOT/"weights/gate.json"


def calibrate(out):
    require(not out.exists(),"existing thresholds")
    m=Model.read(WEIGHTS)
    sample=[]
    controls=[]
    for row,y,which in fitting():
        if which!="dev":
            continue
        for arm in ("incident","repair"):
            if arm=="repair" and y["stratum"]=="overlap":
                continue
            _,rows=m.encode(row["arms"][arm])
            z=m.scores(rows)
            x=vector(rows,z,spectrum(m,rows)["counts"])
            sample.append((x,arm=="incident" and label(z)==m.services.index(y["service"])))
            if arm=="repair":
                controls.append(x)
    fits={"local":fit(sample,6),"spectrum":fit(sample,len(NAMES))}
    points=[values(x,fits) for x in controls]
    thresholds={k:sorted((x[k] for x in points),reverse=True)[len(points)//10] for k in points[0]}
    result=dict(format="manyworlds-gate/1",model=m.fingerprint,features=list(NAMES),source=sha(__file__),
                fits=fits,thresholds=thresholds,n=len(sample),controls=len(controls))
    write(out,result)
    print(len(sample),len(controls),thresholds)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=GATE)
    calibrate(p.parse_args().out)
