"""Supervised paired training. The only fit data are the released triplets.

Deployment only needs a local trace and the static trained table. Never feed
the arm, repair result, plan, IDs, intervention index or ground truth into it.
"""
import argparse
import gzip
import json
import math
from pathlib import Path
import statistics

import torch
from torch import nn
from torch.nn import functional as F

from experiments.io import read,sha,write,labels
from experiments.capture import SERVICES
from experiments.train import domain
from manyworlds.model import parse,features
from manyworlds.v2.model import channel,CHANNELS
from round2.train import minimax,allocations,save_gzip
from round3.capture import ARMS,DATA,stream
from round3.train import development

ROOT=Path("v3/paired")
CACHE=Path(".work/new-round/paired-inputs.gz")
PREV=Path("v3/weights/deployed.json")
KNOTS=(4,8,12,18,25,35,50,68,90,116,148,185,230,285,350,425,515,625,750,925,1300,2000,4000)
RECIPES=("incident","repeat","matched","robust")
SEEDS=(13,41,89)
EPOCHS=22
SCALE=16
RANK=5


def source():
    names=[DATA/(s+"."+ext) for s in ("test","cal") for ext in ("jsonl.gz","capture.json","labels.json")]
    return {str(p):sha(p) for p in names+[PREV,Path("paired/learn.py"),Path("experiments/train.py"),Path("round3/train.py")]}


def fitting():
    # Whole plans stay together. The original v3 trial is no longer a holdout for this model.
    for split in ("cal","test"):
        truth=labels(DATA,split)
        for i,row in enumerate(stream(split)):
            yield row,truth[row["id"]],("dev" if i%5==0 else "train")


def prepare(cache):
    if cache.exists():
        with gzip.open(cache,"rt") as f:
            data=json.load(f)
        if data["inputs"]!=source():
            raise ValueError("stale paired feature cache")
        return data
    background={s:[] for s in SERVICES}
    for row,y,which in fitting():
        if which=="train" and y["stratum"]!="overlap":
            for o in row["arms"]["repair"]:
                for s,t,err in parse(o)[1]:
                    if s in background and not err:
                        background[s].append(t)
    # Upper middle duration absorbs service-specific overhead, with a hard
    # ceiling to avoid learning that an arbitrarily slow service is normal.
    medians={s:min(150000,sorted(a)[3*len(a)//4]) for s,a in background.items()}
    cuts={"clock":{s:[k*1000+medians[s] for k in KNOTS] for s in SERVICES},
          "absolute":{s:[k*1000 for k in KNOTS] for s in SERVICES}}
    result=dict(inputs=source(),cuts=cuts,baselines=medians,train=[],dev=[])
    for row,y,which in fitting():
        parsed=[[parse(o) for o in row["arms"][arm]] for arm in ARMS]
        codes={k:[[features(z,SERVICES,values) for z in records] for records in parsed] for k,values in cuts.items()}
        result[which].append([codes,SERVICES.index(y["service"]),y["injected_indices"],row["id"]])
        if len(result[which])%120==0:
            print(which,len(result[which]),medians,flush=True)
    cache.parent.mkdir(exist_ok=True,parents=True)
    save_gzip(cache,result)
    return result


def prior(grid):
    a=grid[:,0]*23
    alarm=grid[:,3:6].amax(1)
    # A rough weak baseline, retained as a named control.
    return torch.maximum((a-7).clamp(0,8)*0.235,alarm*1.93)


def logit(net,grid):
    return (prior(grid)+net(grid).flatten()).clamp(0,63/SCALE)


def network():
    net=nn.Sequential(nn.Linear(8,24),nn.SiLU(),nn.Linear(24,16),nn.SiLU(),nn.Linear(16,1))
    nn.init.zeros_(net[-1].weight)
    nn.init.zeros_(net[-1].bias)
    return net


def fit(x,y,marked,recipe,seed):
    torch.manual_seed(seed)
    net=network()
    opt=torch.optim.AdamW(net.parameters(),lr=0.009,weight_decay=0.007)
    groups=1 if recipe=="incident" else 2 if recipe=="repeat" else 3
    ids,cells=torch.unique(x[:,:groups].contiguous(),sorted=True,return_inverse=True)
    grid=domain()[ids]
    channels=F.one_hot(torch.tensor([channel(j) for j in ids.tolist()]),3).float()
    channels[ids==0]=0.
    splits=torch.tensor(allocations(3))
    curves=[]
    rng=torch.Generator().manual_seed(seed+9100)
    for epoch in range(EPOCHS):
        if epoch==16:
            opt.param_groups[0]["lr"]*=0.2
        losses=[]
        for batch in torch.randperm(x.shape[0],generator=rng).split(96):
            n=len(batch)
            target=y[batch]
            u=logit(net,grid)*(ids!=0)
            q=u+((u*SCALE).round()/SCALE-u).detach()
            ix=cells[batch]
            v=q[ix]
            best=v.amax(3,keepdim=True)
            active=(v==best)&(v>0)
            keep=active&(active.sum(3,keepdim=True)==1)
            # One trace owns one service. The expression is piecewise smooth
            # between routing boundaries. Do not backpropagate through a tie.
            routed=v*keep
            votes=routed.unsqueeze(-1)*channels[ix]
            top=votes.topk(RANK+2,dim=2).values
            logits=top[:,:,:RANK].sum(2).amax(-1)
            visible=min(2,groups)
            gold=target[:,None].expand(n,visible).reshape(-1)
            observed=logits[:,:visible].reshape(-1,6)
            ce=F.cross_entropy(observed,gold)
            reg=0.03*(1-torch.exp(-2.8*u[ix].amax(3))).mean()
            loss=ce+reg
            if recipe in ("matched","robust"):
                ixrow=torch.arange(n)
                own=logits[ixrow,:,target]
                on=own[:,:2]
                off=own[:,2,None]
                # Same workload with the primary fault switched off. Compare
                # the affected calls to their matched positions and require an
                # incident-level score drop in excess of repeat variation.
                arm=routed.gather(3,target[:,None,None,None].expand(n,3,48,1)).squeeze(-1)
                impact=arm[:,:2]-arm[:,2:3]
                positions=marked[batch][:,None,:]
                paired=(F.softplus(1.15-impact)*positions).sum()/(2*positions.sum())
                sham=(on[:,0]-on[:,1]).abs()
                response=F.softplus(0.7+sham[:,None]+off-on).mean()
                # The maximum allowed effect of the repeat penalty is modest.
                loss=loss+0.115*paired+0.086*response
            if recipe=="robust":
                floor=minimax(top[:,:2].reshape(-1,RANK+2,6,3),gold,RANK,splits)
                rivals=observed.masked_fill(F.one_hot(gold,6).bool(),-1e6)
                loss=loss+0.19*F.softplus(torch.logsumexp(rivals,1)-floor+0.3).mean()
                # Soft penalty on the cost of carrying active votes.
                loss=loss+0.10*(1-torch.exp(-3*u[ix].amax(3))).mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),2.)
            opt.step()
            losses.append(float(loss.detach()))
        if epoch in (0,6,15,EPOCHS-1):
            curves.append([epoch+1,round(statistics.mean(losses),7)])
    return {k:v.tolist() for k,v in net.state_dict().items()},curves


def table(members):
    grid=domain()
    values=[]
    with torch.no_grad():
        for seed in SEEDS:
            net=network()
            if members:
                net.load_state_dict({k:torch.tensor(v,dtype=torch.float32) for k,v in members[str(seed)].items()})
            values.append(logit(net,grid))
        output=(torch.stack(values).mean(0)*SCALE).round().long()
    output[0]=0
    return output.tolist()


def produce(data,style,recipe,path):
    key=style+"-"+recipe
    codes,y,affected,_=zip(*data["train"])
    x=torch.tensor([z[style] for z in codes])
    target=torch.tensor(y)
    marked=torch.zeros(len(x),48)
    for i,indices in enumerate(affected):
        marked[i,indices]=1
    members={}
    traces={}
    if recipe!="rule":
        for seed in SEEDS:
            params,curves=fit(x,target,marked,recipe,seed)
            members[str(seed)]=params
            traces[str(seed)]=curves
            print(key,seed,curves,flush=True)
    spec=dict(format="manyworlds/3",services=list(SERVICES),channels=list(CHANNELS),rank=RANK,
              cuts_ns=data["cuts"][style],votes=table(members),routing="unique-largest-or-zero",
              training=dict(recipe=recipe,style=style,trainer=sha(__file__),files=source(),scale=SCALE,
                            epochs=EPOCHS if members else 0,torch=str(torch.__version__),seeds=SEEDS if members else []))
    dev=[(z[style][0],t,None) for z,t,_,key in data["dev"]]
    result=development(spec,dev)
    print(key,result,flush=True)
    save_gzip(path,dict(spec=spec,dev=result,members=members,curves=traces))


def choose(items):
    metrics={k:z["dev"] for k,z in items.items()}
    # Minimize stable errors at similar accuracy. Include every learning
    # ablation and the simple rule in the competition.
    def utility(v):
        return v["correct"]+0.08*v["stable_correct"]-0.25*v["stable_wrong_or_empty"]-0.0005*v["active"]
    k=max(sorted(items),key=lambda a:utility(metrics[a]))
    return dict(selected=k,development=metrics)


def run(out,dest,cache,action):
    if action=="check":
        with gzip.open(dest/"candidates.json.gz","rt") as f:
            items=json.load(f)
        info=choose(items)
        for k,z in items.items():
            if table(z["members"])!=z["spec"]["votes"]:
                raise ValueError(k)
        if info!=read(dest/"selection.json") or items[info["selected"]]["spec"]!=read(dest/"deployed.json"):
            raise ValueError("deployment differs")
        print("All ten paired-family tables verified",info["selected"])
        return
    data=prepare(cache)
    print("Fit",len(data["train"]),"development",len(data["dev"]),flush=True)
    out.mkdir(parents=True,exist_ok=True)
    items={}
    for style in ("clock","absolute"):
        for recipe in ("rule",*RECIPES):
            key=style+"-"+recipe
            path=out/(key+".json.gz")
            if not path.exists():
                produce(data,style,recipe,path)
            with gzip.open(path,"rt") as f:
                z=json.load(f)
            if z["spec"]["training"]["files"]!=source():
                raise ValueError("stale fit")
            items[key]=z
    info=choose(items)
    dest.mkdir(exist_ok=True,parents=True)
    if any(dest.glob("*.json*")):
        raise FileExistsError("verified weights or incomplete destination")
    save_gzip(dest/"candidates.json.gz",items)
    write(dest/"deployed.json",items[info["selected"]]["spec"])
    write(dest/"selection.json",info)
    print(info,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("all","check"))
    p.add_argument("--cache",type=Path,default=CACHE)
    p.add_argument("--out",type=Path,default=Path(".work/new-round/paired-fits"))
    p.add_argument("--dest",type=Path,default=ROOT/"weights")
    a=p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(a.out,a.dest,a.cache,a.action)
