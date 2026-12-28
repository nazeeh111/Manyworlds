"""Fit a residual on the frozen second-generation table and compare conversions.

The learned correction sees no service identity, timestamps or trace IDs.
The selected model is a portable integer table, independent of PyTorch.
"""
import argparse
import gzip
import json
from pathlib import Path
import statistics

import torch
from torch.nn import functional as F

from experiments.io import read,sha,write
from experiments.train import domain
from manyworlds.v2.model import channel
from round2.corpus import load
from round2.train import allocations, minimax, network, save_gzip
from .train import SEEDS, SCALE, LEVELS, DEST, development, injection_targets

TEACHER=Path("v2/weights/joint.json")
RECIPES=("likelihood","frontier","economy")
EPOCHS=18
RANK=5
TOLERANCE=0.01


def residual(net,x,prev):
    # Bounded correction of each entry before projection onto the 6-bit grid.
    return (prev+1.1*torch.tanh(net(x).flatten())).clamp(0,LEVELS/SCALE)


def fit(x,y,marks,grid,teacher,recipe,seed):
    torch.manual_seed(seed)
    net=network()
    torch.nn.init.zeros_(net[-1].weight)
    torch.nn.init.zeros_(net[-1].bias)
    opt=torch.optim.AdamW(net.parameters(),lr=0.004,weight_decay=0.002)
    ids,ref=torch.unique(x,sorted=True,return_inverse=True)
    xx,prior=grid[ids],teacher[ids]
    routing=F.one_hot(torch.tensor([channel(j) for j in ids.tolist()]),3).float()
    routing[ids==0]=0
    splits=torch.tensor(allocations(3))
    curve=[]
    shuffle=torch.Generator().manual_seed(seed+1000)
    noise=torch.Generator().manual_seed(seed+8000)
    for epoch in range(EPOCHS):
        if epoch==EPOCHS-6:
            opt.param_groups[0]["lr"]*=0.2
        losses=[]
        for batch in torch.randperm(len(y),generator=shuffle).split(120):
            target=y[batch]
            smooth=residual(net,xx,prior)*(ids!=0)
            q=smooth+((smooth*SCALE).round()/SCALE-smooth).detach()
            vals=q[ref[batch]]
            peak=vals.amax(2,keepdim=True)
            hot=(vals==peak)&(peak>0)
            active=(hot&(hot.sum(2,keepdim=True)==1))
            # Straight through the quantizer. The discrete routing decisions
            # are recomputed at each step but have no surrogate gradient.
            ballots=(vals*active).unsqueeze(3)*routing[ref[batch]]
            top=ballots.topk(RANK+2,dim=1).values
            logits=top[:,:RANK].sum(1).amax(2)
            loss=F.cross_entropy(logits,target)+0.12*(smooth-prior).square().mean()
            if recipe!="likelihood":
                low=minimax(top,target,RANK,splits)
                rivals=logits.masked_fill(F.one_hot(target,6).bool(),-1e6)
                worst=F.softplus(torch.logsumexp(rivals,1)-low).mean()
                rate=torch.rand((len(batch),1,1,1),generator=noise)*0.6
                stay=torch.rand((len(batch),48,1,1),generator=noise)>rate
                after=(ballots*stay).topk(RANK,1).values.sum(1).amax(2)
                masked=F.cross_entropy(after,target)
                positions=marks[batch]
                truth=torch.where(positions>=0,positions,6)
                per_trace=F.cross_entropy(torch.cat((vals,torch.ones_like(peak)),2).flatten(0,1),
                                          truth.flatten(),reduction="none")
                local=(per_trace.view_as(truth)*(1+3*(positions>=0))).mean()
                # p_i estimates whether a single trace incurs a nonzero vote.
                # The sum of squared loads penalizes reusing a crowded pool.
                soft=1-torch.exp(-3*smooth[ref[batch]])
                p=soft.amax(2)
                loads=(soft.unsqueeze(3)*routing[ref[batch]]).sum(1)
                work=p.mean()+0.012*loads.square().mean()
                beta=0.115 if recipe=="frontier" else 0.52
                loss=loss+0.30*worst+0.3*masked+0.13*local+beta*work
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),2.)
            opt.step()
            losses.append(float(loss.detach()))
        if epoch in (0,5,11,17):
            curve.append([epoch+1,round(statistics.mean(losses),7)])
    return {k:v.tolist() for k,v in net.state_dict().items()},curve


def deploy(members,prev):
    grid=domain()
    with torch.no_grad():
        outputs=[]
        for seed in SEEDS:
            member=network()
            member.load_state_dict({k:torch.tensor(v,dtype=torch.float32) for k,v in members[str(seed)].items()})
            outputs.append(residual(member,grid,prev))
        arr=(torch.stack(outputs).mean(0)*SCALE).round().long()
    arr[0]=0
    return arr.tolist()


def spec(m,recipe,votes):
    return dict(m,format="manyworlds/3",routing="unique-largest-or-zero",votes=votes,
                training=dict(recipe=recipe,teacher=sha(TEACHER),scale=SCALE,levels=LEVELS,
                              seeds=SEEDS if recipe in RECIPES else [],epochs=EPOCHS if recipe in RECIPES else 0,
                              trainer=sha(__file__),torch=str(torch.__version__)))


def fit_all(folder):
    folder.mkdir(exist_ok=True,parents=True)
    data=load()
    m=read(TEACHER)
    prev=torch.tensor(m["votes"],dtype=torch.float32)/256
    grid=domain()
    x,y,_=zip(*data["splits"]["train"])
    x,y=torch.tensor(x),torch.tensor(y)
    marks,y2=injection_targets(len(y))
    if not torch.equal(y,y2):
        raise ValueError("supervision order")
    for recipe in RECIPES:
        path=folder/(recipe+".json.gz")
        if path.exists():
            raise FileExistsError(path)
        curves,members={},{}
        for seed in SEEDS:
            params,curve=fit(x,y,marks,grid,prev,recipe,seed)
            members[str(seed)]=params
            curves[str(seed)]=curve
            print(recipe,seed,curve,flush=True)
        model=spec(m,recipe,deploy(members,prev))
        dev=development(model,data["splits"]["dev"])
        print(recipe,dev,flush=True)
        save_gzip(path,dict(spec=model,dev=dev,members=members,curve=curves))


def compile_all(folder):
    m=read(TEACHER)
    prev=torch.tensor(m["votes"],dtype=torch.float32)/256
    a={}
    for name in RECIPES:
        with gzip.open(folder/(name+".json.gz"),"rt") as f:
            row=json.load(f)
        if row["spec"]["training"]["trainer"]!=sha(__file__) or row["spec"]["votes"]!=deploy(row["members"],prev):
            raise ValueError("fit provenance mismatch")
        a[name]=row
    dev=load()["splits"]["dev"]
    control=spec(m,"conversion",[round(v/16) for v in m["votes"]])
    a["conversion"]=dict(spec=control,dev=development(control,dev))
    return a


def decide(scratch,residuals):
    # Equal admissibility for simple controls. Report all candidates and
    # explicitly record any loss to the unmodified teacher.
    candidates={**scratch,**residuals}
    metrics={k:row["dev"] for k,row in candidates.items()}
    best=max(x["correct"] for x in metrics.values())
    eligible=[k for k,x in metrics.items() if x["correct"]>=best-TOLERANCE*x["windows"]]
    chosen=max(sorted(eligible),key=lambda k:metrics[k]["utility"])
    return candidates[chosen]["spec"],dict(selected=chosen,eligible=sorted(eligible),results=metrics)


def select(folder,dest,check):
    with gzip.open(dest/"candidates.json.gz","rt") as f:
        scratch=json.load(f)
    path=dest/"residuals.json.gz"
    if check:
        with gzip.open(path,"rt") as f:
            a=json.load(f)
        prev=torch.tensor(read(TEACHER)["votes"],dtype=torch.float32)/256
        for k in RECIPES:
            if a[k]["spec"]["votes"]!=deploy(a[k]["members"],prev):
                raise ValueError(k)
        model,result=decide(scratch,a)
        if model!=read(dest/"deployed.json") or result!=read(dest/"selection.json"):
            raise ValueError("selection mismatch")
    else:
        a=compile_all(folder)
        model,result=decide(scratch,a)
        save_gzip(path,a)
        write(dest/"deployed.json",model)
        write(dest/"selection.json",result)
    print("Deployment",result["selected"],result["results"][result["selected"]],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("fit","select","check","all"))
    parser.add_argument("--out",type=Path,default=Path(".work/refine-three"))
    parser.add_argument("--dest",type=Path,default=DEST)
    a=parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if a.action in ("fit","all"):
        fit_all(a.out)
    if a.action!="fit":
        select(a.out,a.dest,a.action=="check")
