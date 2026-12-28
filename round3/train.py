"""Quantization-aware single-owner training. Works with v1/v2 train and dev only."""
import argparse
import gzip
import json
from pathlib import Path
import statistics
import torch
from torch.nn import functional as F
from experiments.capture import SERVICES
from experiments.io import sha, labels, write, read
from experiments.train import domain
from manyworlds.v2.model import CHANNELS, channel
from round2.corpus import load, ROOTS
from round2.train import network, allocations, minimax, save_gzip

SEEDS=(17,43,101)
RANKS=(5,9)
FAMILIES=("joint","erm","ablate","thin")
EPOCHS=30
SCALE=16
LEVELS=63
DEST=Path("v3/weights")
CACHE=Path(".work/fit-three")


def injection_targets(n):
    # The intervention position is supervision during fitting only.
    ys=[]
    for root in ROOTS:
        for key,q in sorted(labels(root,"train").items()):
            row=[-1]*48
            for j in q["injected_indices"]:
                row[j]=SERVICES.index(q["service"])
            ys.append([row,SERVICES.index(q["service"])])
    if len(ys)!=n:
        raise ValueError("training records out of order")
    return torch.tensor([a for a,b in ys]),torch.tensor([b for a,b in ys])


def raw(net,x):
    return (F.softplus(net(x).squeeze(-1))-0.11).clamp(0,LEVELS/SCALE)


def fit(x,y,marks,grid,rank,family,seed):
    torch.manual_seed(seed)
    net=network()
    opt=torch.optim.AdamW(net.parameters(),lr=0.013,weight_decay=0.003)
    ids,ref=torch.unique(x,sorted=True,return_inverse=True)
    xx=grid[ids]
    routing=F.one_hot(torch.tensor([channel(i) for i in ids.tolist()]),3).float()
    routing[ids==0]=0
    splits=torch.tensor(allocations(3))
    curve=[]
    # Hold minibatch permutations fixed across ablations.
    shuffle=torch.Generator().manual_seed(seed+1000)
    drop=torch.Generator().manual_seed(seed+2000)
    for epoch in range(EPOCHS):
        if epoch==EPOCHS-7:
            opt.param_groups[0]["lr"]*=0.25
        losses=[]
        for batch in torch.randperm(len(y),generator=shuffle).split(120):
            target=y[batch]
            vals=raw(net,xx)*(ids!=0)
            quant=(vals*SCALE).round()/SCALE
            q=vals+(quant-vals).detach() if epoch>=5 else vals
            u=q[ref[batch]]
            # Exact routing on the forward pass, smooth competition on the backward pass.
            best=u.amax(-1,keepdim=True)
            hot=(best==u)&(best>0)
            gate=(hot & (hot.sum(-1,keepdim=True)==1)).float()
            soft=F.softmax(u*5.,dim=2)
            vote=u*(gate+(soft-soft.detach()))
            v=vote.unsqueeze(-1)*routing[ref[batch]]
            top=v.topk(rank+2,dim=1).values
            logits=top[:,:rank].sum(1).amax(2)
            loss=F.cross_entropy(logits,target)
            scale=min(1.,epoch/7)
            if family!="erm":
                floor=minimax(top,target,rank,splits)
                rivals=logits.masked_fill(F.one_hot(target,len(SERVICES)).bool(),-1e6)
                risk=F.softplus(torch.logsumexp(rivals,dim=1)-floor+0.25).mean()
                # Take a separate random complement for each example and each epoch.
                rate=torch.rand((len(batch),1,1,1),generator=drop)*0.65
                stay=(torch.rand((len(batch),48,1,1),generator=drop)>rate)
                sub=(v*stay).topk(rank,dim=1).values.sum(1).amax(2)
                loss=loss+scale*(0.20*risk+0.21*F.cross_entropy(sub,target))
                if family!="ablate":
                    # An observed trace with a primary intervention should prefer its owner.
                    # Include a background logit for the many traces with no such event.
                    truth=marks[batch]
                    matches=truth>=0
                    aux=torch.cat([u*1.8,torch.full_like(u[:,:,:1],1.85)],dim=2)
                    gold=torch.where(matches,truth,len(SERVICES))
                    costs=F.cross_entropy(aux.flatten(0,1),gold.flatten(),reduction="none")
                    loss=loss+scale*0.095*(costs.view_as(truth)*(1+3*matches)).mean()
                # A retained nonzero row costs bytes and introduces a branch.
                # Penalize a smooth count of active records and heavy channels.
                weight={"joint":0.10,"thin":0.37,"ablate":0.10}[family]
                soft_on=1-torch.exp(-4*vals[ref[batch]].amax(2))
                sizes=(soft_on.unsqueeze(2)*soft).sum(1)
                loss=loss+scale*weight*(soft_on.mean()+0.13*torch.log1p(sizes).mean())
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),5.)
            opt.step()
            losses.append(float(loss.detach()))
        if epoch in (0,4,9,19,EPOCHS-1):
            curve.append([epoch+1,round(statistics.mean(losses),7)])
    return {k:v.tolist() for k,v in net.state_dict().items()},curve


def table(members):
    grid=domain()
    arrays=[]
    with torch.no_grad():
        for seed in SEEDS:
            member=network()
            member.load_state_dict({k:torch.tensor(v,dtype=torch.float32) for k,v in members[str(seed)].items()})
            arrays.append(raw(member,grid))
    out=(torch.stack(arrays).mean(0)*SCALE).round().long()
    out[0]=0
    return out.tolist()


def development(spec,dev):
    n=len(dev)
    count=safe=failed=active=none=0
    rank=spec["rank"]
    for codes,target,sizes in dev:
        sums=[[[] for _ in range(3)] for _ in SERVICES]
        for row in codes:
            vals=[spec["votes"][code] for code in row]
            m=max(vals)
            if m==0 or vals.count(m)>1:
                continue
            s=vals.index(m)
            sums[s][channel(row[s])].append(m)
            active+=1
        for channels in sums:
            for x in channels:
                x.sort(reverse=True)
        vals=[max(sum(x[:rank]) for x in group) for group in sums]
        if not max(vals):
            none+=1
            failed+=1
            continue
        w=vals.index(max(vals))
        # True if no two deletions of winner votes let a rival reach the top, or erase all support.
        floor=min(max(sum(x[k:k+rank]) for x,k in zip(sums[w],a)) for a in allocations(3))
        robust=floor>=max(1,max(v+int(i<w) for i,v in enumerate(vals) if i!=w))
        count+=w==target
        safe+=robust and w==target
        failed+=robust and w!=target
    utility=(count+0.19*safe-0.65*failed-0.002*active)/n-0.0005*rank
    return dict(windows=n,correct=count,stable_correct=safe,stable_wrong_or_empty=failed,
                empty=none,active=active,utility=round(utility,9))


def train(recipe,rank,out):
    path=out/f"{recipe}-{rank}.json.gz"
    if path.exists():
        raise FileExistsError(path)
    data=load()
    codes,y,_=zip(*data["splits"]["train"])
    x,y=torch.tensor(codes),torch.tensor(y)
    marks,y2=injection_targets(len(y))
    if not torch.equal(y,y2):
        raise ValueError("supervision mismatch")
    print("train",len(y),"dev",len(data["splits"]["dev"]),recipe,rank,flush=True)
    grid=domain()
    curves,members={},{}
    for seed in SEEDS:
        params,curve=fit(x,y,marks,grid,rank,recipe,seed)
        curves[str(seed)]=curve
        members[str(seed)]=params
        print(recipe,rank,seed,curve,flush=True)
    spec=dict(format="manyworlds/3",services=list(SERVICES),channels=list(CHANNELS),rank=rank,
              cuts_ns=data["cuts_ns"],votes=table(members),routing="unique-largest-or-zero",
              training=dict(recipe=recipe,seeds=SEEDS,epochs=EPOCHS,scale=SCALE,levels=LEVELS,
                            files=data["files"],trainer=sha(__file__),torch=str(torch.__version__)))
    stats=development(spec,data["splits"]["dev"])
    print(recipe,rank,stats,flush=True)
    out.mkdir(parents=True,exist_ok=True)
    save_gzip(path,dict(spec=spec,dev=stats,members=members,curve=curves))


def select(out,dest):
    results={}
    for recipe in FAMILIES:
        for rank in RANKS:
            k=f"{recipe}-{rank}"
            with gzip.open(out/(k+".json.gz"),"rt") as f:
                item=json.load(f)
            if item["spec"]["training"]["trainer"]!=sha(__file__) or item["spec"]["votes"]!=table(item["members"]):
                raise ValueError(k)
            results[k]=item
    chosen=max((k for k in results if k.startswith(("joint-","thin-"))),key=lambda k:results[k]["dev"]["utility"])
    rank=results[chosen]["spec"]["rank"]
    print("Selected",chosen,flush=True)
    dest.mkdir(exist_ok=True,parents=True)
    if any(dest.glob("*.json*")):
        raise FileExistsError("new output directory required")
    for family,key in (("model",chosen),("erm",f"erm-{rank}"),("ablate",f"ablate-{rank}")):
        write(dest/(family+".json"),results[key]["spec"])
    write(dest/"development.json",dict(selected=chosen,results={k:v["dev"] for k,v in results.items()}))
    save_gzip(dest/"candidates.json.gz",results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=(*FAMILIES,"all","select","check"))
    p.add_argument("--rank",type=int,choices=RANKS)
    p.add_argument("--out",type=Path,default=CACHE)
    p.add_argument("--dest",type=Path,default=DEST)
    a=p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if a.action=="check":
        with gzip.open(a.dest/"candidates.json.gz","rt") as f:
            records=json.load(f)
        for key,obj in records.items():
            if table(obj["members"])!=obj["spec"]["votes"]:
                raise ValueError(key)
        for file in ("model","erm","ablate"):
            obj=read(a.dest/(file+".json"))
            key=obj["training"]["recipe"]+"-"+str(obj["rank"])
            if records[key]["spec"]!=obj:
                raise ValueError(key)
        print("All eight ensembles and three deployed tables agree.")
    else:
        for family in FAMILIES:
            if a.action in (family,"all"):
                for rank in RANKS:
                    if a.rank in (None,rank):
                        train(family,rank,a.out)
        if a.action in ("select","all"):
            select(a.out,a.dest)
