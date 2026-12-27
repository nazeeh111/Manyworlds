"""Train a small shared evidence network, then compile the finite domain exactly."""
import argparse
import itertools
from pathlib import Path
import statistics

import torch
from torch import nn
from torch.nn import functional as F

from manyworlds.audit import solve
from manyworlds.model import features, index, parse, SIZE
from .capture import SERVICES
from .io import labels, sha, stream, write

SEEDS = (17, 43, 101)
RANKS = (4, 7, 12)
EPOCHS = 40
SCALE = 256
K = 2


def calibrate(reference):
    times = {s:[] for s in SERVICES}
    for o in reference:
        for s,ns,_ in parse(o)[1]:
            if s in times:
                times[s].append(ns)
    cuts = {}
    for s,xx in times.items():
        # Relative to a typical service latency, plus fixed steps for very fast peers.
        center = max(4000,int(statistics.median(xx)))
        cuts[s] = [int(center*2**((i-4)/2.8)) + i*1000 for i in range(23)]
    return cuts


def corpus(folder, split, cuts):
    assert split in ("train","dev")
    y = labels(folder,split)
    rows,targets = [],[]
    for key,obs in stream(folder,split):
        if key=="reference":
            continue
        rows.append([features(parse(o),SERVICES,cuts) for o in obs])
        targets.append(SERVICES.index(y[key]["service"]))
    assert len(rows)==len(y)
    return torch.tensor(rows),torch.tensor(targets)


def domain():
    rows = [[0.]*8]
    for a,b,e,l,t,g in itertools.product(range(24),range(8),range(2),range(3),range(2),range(2)):
        assert len(rows)==index(a,b,e,l,t,g)
        rows.append([a/23,b/7,(a-3*b)/23,e,float(l==1),float(l==2),t,g])
    assert len(rows)==SIZE
    return torch.tensor(rows,dtype=torch.float32)


def fit(x,y,rank,mode,seed,grid):
    torch.manual_seed(seed)
    net = nn.Sequential(nn.Linear(8,32),nn.SiLU(),nn.Linear(32,16),nn.SiLU(),nn.Linear(16,1))
    opt = torch.optim.AdamW(net.parameters(),lr=0.012,weight_decay=0.003)
    # Train against the finite domain actually used in this batch of incidents.
    ids,inv = torch.unique(x,sorted=True,return_inverse=True)
    assert ids[0]==0
    xx = grid[ids]
    curve = []
    for epoch in range(EPOCHS):
        if epoch==30:
            opt.param_groups[0]["lr"] *= 0.25
        order = torch.randperm(len(x))
        losses = []
        for batch in order.split(90):
            target = y[batch]
            scores = F.softplus(net(xx).squeeze(-1)).clamp(max=4095/SCALE)
            scores = scores*(ids!=0)
            v = scores[inv[batch]]
            top = v.topk(rank+K,dim=1).values
            logits = top[:,:rank].sum(1)
            loss = F.cross_entropy(logits,target)
            if mode=="joint":
                # A differentiable version of the auditor's inexpensive sufficient
                # condition. No adversarial examples or labels from dev/test.
                floor = top[:,K:K+rank].sum(1).gather(1,target[:,None])
                rivals = logits.masked_fill(F.one_hot(target,len(SERVICES)).bool(),-1e6)
                proof = F.softplus(torch.logsumexp(rivals,dim=1,keepdim=True)-floor+0.5)
                # Shared strong votes are where independent bounds overestimate harm.
                own = v.gather(2,target[:,None,None].expand(-1,v.size(1),1))
                shared = torch.minimum(own,v).masked_fill(F.one_hot(target,len(SERVICES))[:,None].bool(),0)
                overlap = shared.max(2).values.topk(K,dim=1).values.mean()
                ramp = min(1.,epoch/10)
                loss = loss + ramp*(0.32*proof.mean()+0.045*overlap+0.01*v.mean())
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),5.)
            opt.step()
            losses.append(loss.item())
        if epoch in (0,9,19,29,EPOCHS-1):
            curve.append([epoch+1,round(statistics.mean(losses),6)])
    with torch.no_grad():
        out = F.softplus(net(grid).flatten()).clamp(max=4095/SCALE)
        out[0]=0.
    return out,curve


def metrics(values,rank,dev):
    x,y = dev
    pred = torch.tensor(values,dtype=torch.int64)[x].tolist()
    n = len(y)
    correct = robust = wrong = transitions = direct = 0
    for votes,truth in zip(pred,y.tolist()):
        out = solve(votes,rank,len(SERVICES),K)
        ok = out["winner"]==truth
        correct += ok
        robust += ok and out["status"]=="stable"
        wrong += not ok and out["status"]=="stable"
        direct += not out["work"]["dp_rivals"]
        transitions += out["work"]["transitions"]
    # Development selection rewards only correct answers and penalizes work.
    utility = (correct+0.30*robust-0.15*wrong-0.00015*transitions)/n-0.001*rank
    return dict(n=n,correct=correct,stable_correct=robust,stable_wrong=wrong,shortcut=direct,
                dp_transitions=transitions,utility=round(utility,8))


def train(folder, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    grid = domain()
    key,ref = next(stream(folder,"train"))
    assert key=="reference"
    cuts = calibrate(ref)
    x,y = corpus(folder,"train",cuts)
    dev = corpus(folder,"dev",cuts)
    print("training incidents",x.shape,"validation",dev[0].shape,flush=True)
    results,weights = {},{}
    for rank in RANKS:
        for mode in ("erm","joint"):
            name = f"{mode}-{rank}"
            trials,curves = [],{}
            for seed in SEEDS:
                out,curve = fit(x,y,rank,mode,seed,grid)
                trials.append(out)
                curves[str(seed)]=curve
            values = (torch.stack(trials).mean(0)*SCALE).round().long().tolist()
            summary = metrics(values,rank,dev)
            print(name,summary,flush=True)
            results[name] = dict(summary,training_curves=curves)
            weights[name] = {"format":"manyworlds/1","services":list(SERVICES),"rank":rank,"cuts_ns":cuts,
                 "votes":values,"training":{"recipe":name,"seeds":list(SEEDS),"epochs":EPOCHS,"scale":SCALE,
                 "train_sha256":sha(folder/"train.jsonl.gz"),"train_labels_sha256":sha(folder/"train.labels.json")}}
    # The target is a joint model. A matched-rank ERM and strongest ERM by
    # dev top-1 are both frozen, even if one beats it.
    best = max((n for n in results if n.startswith("joint-")), key=lambda n:results[n]["utility"])
    best_base = max((n for n in results if n.startswith("erm-")),key=lambda n:(results[n]["correct"],results[n]["utility"]))
    selection = {"joint":best,"matched":best.replace("joint","erm"),"best_erm":best_base}
    for key,name in selection.items():
        write(output/(key+".json"),weights[name])
    write(output/"development.json",{"candidates":results,"selected":selection,"torch":str(torch.__version__)})
    print("selected",selection,flush=True)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data",type=Path,default=Path("data"))
    ap.add_argument("--out",type=Path,default=Path("weights"))
    args = ap.parse_args()
    if (args.out/"joint.json").exists():
        ap.error("use an empty output directory for a retraining run")
    train(args.data,args.out)
