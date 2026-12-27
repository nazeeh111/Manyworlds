"""Train for contact with the two-deletion decision boundary.

All objectives use the same architecture and input order at a given rank.
The joint loss gives the attacking traces a single budget across channels.
The first proof attempt can succeed by a bound or a concrete witness.
"""
import argparse
import gzip
import itertools
import json
from pathlib import Path
import statistics

import torch
from torch import nn
from torch.nn import functional as F

from experiments.capture import SERVICES
from experiments.io import read, sha, write
from experiments.train import domain
from manyworlds.model import canonical
from manyworlds.v2.audit import solve
from manyworlds.v2.model import CHANNELS, Model, channel
from .corpus import load

SEEDS=(17,43,101)
RANKS=(5,9)
EPOCHS=32
SCALE=256
BUDGET=2
DEST=Path("v2/weights")
FAMILIES=("joint","erm","pooled")


def allocations(width):
    return [a for a in itertools.product(range(BUDGET+1),repeat=width) if sum(a)==BUDGET]


def minimax(top, target, rank, splits):
    """Minimum over legal allocations of the largest surviving channel."""
    own=top[torch.arange(len(target)),:,target,:]
    after=torch.stack([own[:,b:b+rank].sum(1) for b in range(BUDGET+1)],dim=1)
    return after[:,splits,torch.arange(top.shape[-1])].amax(2).amin(1)


def network():
    return nn.Sequential(nn.Linear(8,32),nn.SiLU(),nn.Linear(32,16),nn.SiLU(),nn.Linear(16,1))


def votes(net,grid):
    # Suppress uninformative alarm tails, with no negative votes.
    return (F.softplus(net(grid).squeeze(-1))-0.04).clamp(0,4095/SCALE)


def fit(x,y,grid,rank,recipe,seed):
    torch.manual_seed(seed)
    net=network()
    opt=torch.optim.AdamW(net.parameters(),lr=0.012,weight_decay=0.003)
    width=1 if recipe=="pooled" else 3
    splits=torch.tensor(allocations(width))
    ids,decode=torch.unique(x,sorted=True,return_inverse=True)
    routing=F.one_hot(torch.tensor([channel(i)%width for i in ids.tolist()]),width).float()
    routing[ids==0]=0.
    xx=grid[ids]
    curve=[]
    for epoch in range(EPOCHS):
        net.train()
        if epoch==24:
            opt.param_groups[0]["lr"]*=0.25
        losses=[]
        for batch in torch.randperm(len(y)).split(120):
            target=y[batch]
            table=votes(net,xx)[:,None]*routing
            v=table[decode[batch]]
            top=v.topk(rank+BUDGET,dim=1).values
            logits=top[:,:rank].sum(1).amax(2)
            loss=F.cross_entropy(logits,target)
            if recipe!="erm":
                floor=minimax(top,target,rank,splits)
                mask=F.one_hot(target,len(SERVICES)).bool()
                rivals=logits.masked_fill(mask,-1e6)
                margin=torch.logsumexp(rivals,dim=1)-floor
                # Shared alarms are where the worst-case attack against the
                # true service may also remove its opponent's evidence.
                strength=v.sum(3)
                own=strength.gather(2,target[:,None,None].expand(-1,x.size(1),1)).squeeze(-1)
                other=strength.masked_fill(mask[:,None,:],0).amax(2)
                conflict=torch.minimum(own,other).topk(BUDGET,dim=1).values.mean()
                penalty=0.24*F.softplus(margin+0.35).mean()+0.055*conflict+0.015*strength.mean()
                loss=loss+min(1.,epoch/8)*penalty
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),5.)
            opt.step()
            losses.append(float(loss.detach()))
        if epoch in (0,7,15,23,EPOCHS-1):
            curve.append([epoch+1,round(statistics.mean(losses),7)])
    return {k:v.tolist() for k,v in net.state_dict().items()},curve


def compile_table(members):
    grid=domain()
    arrays=[]
    with torch.no_grad():
        for seed in SEEDS:
            member=network()
            params={k:torch.tensor(v,dtype=torch.float32) for k,v in members[str(seed)].items()}
            member.load_state_dict(params,strict=True)
            arrays.append(votes(member,grid))
    out=(torch.stack(arrays).mean(0)*SCALE).round().long()
    out[0]=0
    return out.tolist()


def evaluate(spec,dev):
    model=Model.from_dict(spec)
    n,correct,safe,wrong,search,states,zeros,total=len(dev),0,0,0,0,0,0,0
    for codes,target,_ in dev:
        rows=[tuple(v for i in x for v in model.table[i]) for x in codes]
        result=solve(model,rows,BUDGET)
        ok=result["winner"]==target
        correct+=ok
        stable=result["status"]=="stable"
        safe+=stable and ok
        wrong+=stable and not ok
        search+=result["work"]["path"]=="search"
        states+=result["work"]["states"]
        zeros+=sum(model.table[i][channel(i)%model.width]==0 for x in codes for i in x if i)
        total+=sum(bool(i) for x in codes for i in x)
    # Select within the joint family using only independent dev windows.
    utility=(correct+0.25*safe-0.5*wrong-0.25*search-0.002*states)/n-0.0005*model.rank
    return dict(n=n,correct=correct,stable_correct=safe,stable_wrong=wrong,search=search,states=states,
                inactive_fraction=round(zeros/total,6),utility=round(utility,8))


def save_gzip(path,obj):
    with path.open("xb") as stream,gzip.GzipFile(filename="",fileobj=stream,mode="wb",mtime=0) as out:
        out.write(canonical(obj))


def train_family(recipe,out):
    data=load()
    by_split=data["splits"]
    grid=domain()
    codes,y,_=zip(*by_split["train"])
    x,y=torch.tensor(codes),torch.tensor(y)
    print(recipe,"training",x.shape,"development",len(by_split["dev"]),flush=True)
    results={}
    for rank in RANKS:
        curves,members={},{}
        for seed in SEEDS:
            params,curve=fit(x,y,grid,rank,recipe,seed)
            curves[str(seed)]=curve
            members[str(seed)]=params
            print(recipe,rank,seed,curve,flush=True)
        spec={"format":"manyworlds/2","services":list(SERVICES),"rank":rank,
              "channels":["any"] if recipe=="pooled" else list(CHANNELS),
              "cuts_ns":data["cuts_ns"],"votes":compile_table(members),
              "training":{"recipe":recipe,"seeds":list(SEEDS),"epochs":EPOCHS,"scale":SCALE,
                          "files":data["files"],"trainer":sha(__file__),"torch":str(torch.__version__)}}
        result=evaluate(spec,by_split["dev"])
        results[str(rank)]={"spec":spec,"metrics":result,"members":members,"training_curves":curves}
        print(recipe,rank,result,flush=True)
    out.mkdir(parents=True,exist_ok=True)
    save_gzip(out/(recipe+".json.gz"),results)


def select(dest,out):
    data={}
    for name in FAMILIES:
        with gzip.open(out/(name+".json.gz"),"rt") as f:
            data[name]=json.load(f)
    dest.mkdir(parents=True,exist_ok=True)
    if any((dest/name).exists() for name in ["development.json","networks.json.gz",*[f+".json" for f in FAMILIES]]):
        raise FileExistsError("use a new weight directory")
    ranking=data["joint"]
    best=max(map(str,RANKS),key=lambda r:ranking[r]["metrics"]["utility"])
    development={"rank":int(best),"candidates":{}}
    floats={}
    for family,trials in data.items():
        for rank,candidate in trials.items():
            if candidate["spec"]["training"]["trainer"]!=sha(__file__):
                raise ValueError("inconsistent trainer")
            development["candidates"][family+"-"+rank]={k:candidate[k] for k in ("metrics","training_curves")}
        chosen=trials[best]
        floats[family]=chosen["members"]
        write(dest/(family+".json"),chosen["spec"])
    save_gzip(dest/"networks.json.gz",floats)
    write(dest/"development.json",development)
    print("selected joint rank",best,flush=True)
    check(dest)


def check(dest):
    with gzip.open(dest/"networks.json.gz","rt") as f:
        floats=json.load(f)
    for family in FAMILIES:
        spec=read(dest/(family+".json"))
        if compile_table(floats[family])!=spec["votes"]:
            raise ValueError("network compilation differs for "+family)
        print(family,"all 4,609 entries match",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=(*FAMILIES,"select","check","all"))
    ap.add_argument("--out",type=Path,default=Path(".work/v2-fitting"))
    ap.add_argument("--dest",type=Path,default=DEST)
    args=ap.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    for recipe in FAMILIES:
        if args.action in ("all",recipe):
            train_family(recipe,args.out)
    if args.action in ("all","select"):
        select(args.dest,args.out)
    if args.action=="check":
        check(args.dest)
