"""Fit a shared linear readout solely on Nezha's earlier day per system."""
import argparse
from pathlib import Path

import torch
from torch.nn import functional as F

from experiments.io import sha, write
from .nezha_features import load
from .transfer import BASIS, MODEL, RANK, inputs

EPOCHS=100
SCALE=512


def examples(cases):
    n=max(len(q["rows"]) for q in cases)
    classes=max(len(q["services"]) for q in cases)
    identifiers={}
    records=[]
    target=[]
    for episode in cases:
        rows=[]
        for trace in episode["rows"]:
            row=[0]*classes
            for c,*vector in trace:
                h,basis=inputs(vector,episode["floors"][c])
                row[c]=identifiers.setdefault((h,basis),len(identifiers)+1)
            rows.append(row)
        rows.extend([[0]*classes]*(n-len(rows)))
        records.append(rows)
        target.append(episode["services"].index(episode["truth"]))
    features=torch.tensor([[0]*len(BASIS)]+[list(x) for _,x in identifiers],dtype=torch.float64)/16
    heads=F.one_hot(torch.tensor([0]+[h for h,_ in identifiers]),3).double()
    heads[0]=0.
    return features,heads,torch.tensor(records),torch.tensor(target)


def fit(cases):
    # All observed candidates take part. The shared readout sees no service,
    # time, operation or incident IDs. No later-day measurements are opened.
    features,heads,x,y=examples(cases)
    w0=torch.tensor([.5,.6,0,0,.1,0,.1,0,.4,.8,.3,.1,0,0,0,0],dtype=torch.float64)
    if w0.numel()!=len(BASIS):
        raise ValueError("inconsistent transfer basis")
    weights=w0.clone().requires_grad_()
    bias=torch.tensor(-.65,dtype=torch.float64,requires_grad=True)
    opt=torch.optim.Adam([weights,bias],lr=.025)
    curve=[]
    for epoch in range(EPOCHS):
        if epoch==75:
            opt.param_groups[0]["lr"]*=.25
        total=0.
        for indices in torch.arange(len(cases)).split(8):
            val=features @ weights + bias
            # The forward pass uses the hard floor. A small surrogate slope
            # below zero lets the model recover a suppressed symptom.
            slope=.06*val.clamp(max=0)
            vote=(val.clamp(0,4095/SCALE)+slope-slope.detach())[:,None]*heads
            top=vote[x[indices]].topk(RANK+2,dim=1).values
            batch=y[indices]
            full=top[:,:RANK].sum(1).amax(2)
            truth=top[torch.arange(len(indices)),:,batch,:]
            after=[truth[:,k:k+RANK].sum(1) for k in range(3)]
            floor=torch.stack([torch.stack([after[j][:,h] for h,j in enumerate(allocation)],1).amax(1)
                  for allocation in ((2,0,0),(1,1,0),(1,0,1),(0,2,0),(0,1,1),(0,0,2))],1).amin(1)
            valid=torch.tensor([len(cases[i]["services"]) for i in indices.tolist()])
            invalid=torch.arange(full.size(1))[None,:]>=valid[:,None]
            full=full.masked_fill(invalid,-1e6)
            base=F.cross_entropy(full,batch,reduction="none")
            other=full.masked_fill(F.one_hot(batch,full.size(1)).bool(),-1e6)
            bound=F.softplus(torch.logsumexp(other,1)-floor+.25)
            loss=(base+.2*bound).sum()/len(cases)
            loss.backward()
            total+=loss.item()
        penalty=.12*((weights-w0)**2).sum()+.03*(bias+.65)**2
        penalty.backward()
        opt.step()
        opt.zero_grad(set_to_none=True)
        if (epoch+1)%20==0 or epoch==0:
            curve.append([epoch+1,round(total,7)])
            print(curve[-1],flush=True)
    return dict(format="manyworlds-nezha-readout/1",rank=RANK,basis=list(BASIS),scale=SCALE,
                coefficients=(weights.detach()*SCALE/16).round().long().tolist(),
                intercept=int((bias.detach()*SCALE).round()),curve=curve,
                training=dict(cases=len(cases),features=sha("v2/data/nezha-early.json.gz"),
                              code=sha(__file__),epochs=EPOCHS,torch=str(torch.__version__)))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=MODEL)
    a=ap.parse_args()
    if a.out.exists():
        ap.error("use a new output path")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    result=fit(load("early"))
    write(a.out,result)
    print(result,flush=True)
