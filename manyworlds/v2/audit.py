"""A shared deletion budget, then an exact search over active support."""
from collections import defaultdict
import heapq

from ..model import digest, require, uint, winner

DEFAULT_LIMIT = 100000


def head_sum(order, rank):
    return sum(value for value,_ in order[:rank])


def floors(rows, start, width, rank, budget):
    """Yield the tight minimum of the leading class after 0..budget drops.

    Each trace has a positive vote in at most one channel per service.
    For each channel make a decreasing stream of top-r sums after removing
    its largest 0, 1, ... votes. Pop the largest remaining stream head.
    """
    orders=[]
    heap=[]
    for h in range(width):
        seq=sorted(((row[start+h],i) for i,row in enumerate(rows) if row[start+h]),reverse=True)
        orders.append(seq)
        heap.append((-head_sum(seq,rank),h,0))
    heapq.heapify(heap)
    removed=[]
    for depth in range(budget+1):
        neg,h,j=heap[0]
        yield -neg, tuple(removed)
        if not neg or depth==budget:
            return
        seq=orders[h]
        value,i=seq[j]
        removed.append(i)
        backup=seq[j+rank][0] if j+rank<len(seq) else 0
        heapq.heapreplace(heap,(neg+value-backup,h,j+1))


def branches(model, rows, w, depth, ceiling, counters):
    """Find any change through depth. Equal vote rows are interchangeable."""
    groups=defaultdict(list)
    for i,row in enumerate(rows):
        groups[row].append(i)
    identity={i:k for k,g in enumerate(groups.values()) for i in g}
    members=list(groups.values())
    start=w*model.width
    frontier={(): ()}
    for level in range(1,depth+1):
        upcoming={}
        for key,removed in frontier.items():
            strongest=None
            for h in range(start,start+model.width):
                pool=heapq.nlargest(model.rank,((r[h],i) for i,r in enumerate(rows) if r[h] and i not in removed))
                score=head_sum(pool,model.rank)
                if strongest is None or score>strongest[0]:
                    strongest=score,pool
            # At least one of these traces must disappear. Keeping them
            # all keeps this score and can only lower the other services.
            for _,i in strongest[1]:
                group=identity[i]
                next_key=tuple(sorted((*key,group)))
                if next_key in upcoming:
                    counters["rejoins"]+=1
                    continue
                if counters["states"]>=ceiling:
                    return "unresolved",(),level-1
                counters["states"]+=1
                j=members[group][key.count(group)]
                gone=removed+(j,)
                if winner(model.scores([r for k,r in enumerate(rows) if k not in gone]))!=w:
                    return "flip",gone,level-1
                upcoming[next_key]=gone
        frontier=upcoming
        if not frontier:
            break
    return "stable",(),depth


def solve(model, rows, budget=2, limit=DEFAULT_LIMIT):
    require(uint(budget,2**31-1) and uint(limit,2**63-1),"invalid budget or search limit")
    base=model.scores(rows)
    w=winner(base)
    rival=max(z+int(c<w) for c,z in enumerate(base) if c!=w)
    end=min(budget,len(rows))
    counters={"states":0,"rejoins":0,"floor_steps":0,"path":"bound"}
    safe=budget
    status,gone="stable",()
    for floor,cut in floors(rows,w*model.width,model.width,model.rank,end):
        counters["floor_steps"]+=1
        if floor>=rival:
            continue
        safe=len(cut)-1
        if winner(model.scores([row for i,row in enumerate(rows) if i not in cut]))!=w:
            status,gone="flip",cut
            counters["path"]="witness"
        else:
            counters["path"]="search"
            status,gone,completed=branches(model,rows,w,end,limit,counters)
            safe=budget if status=="stable" else max(safe,completed)
        break
    return {"status":status,"winner":w,"scores":list(base),"removed":sorted(gone),
            "certified_through":safe,"work":counters}


def audit(model, observations, budget=2, limit=DEFAULT_LIMIT):
    ids,rows=model.encode(observations)
    result=solve(model,rows,budget,limit)
    chosen=result.pop("removed")
    result.update(format="manyworlds-proof/2",budget=budget,model=model.fingerprint,
                  incident=digest(observations),diagnosis=model.services[result.pop("winner")],
                  deleted=[ids[i] for i in chosen])
    if chosen:
        after=model.scores([row for i,row in enumerate(rows) if i not in chosen])
        result.update(after_scores=list(after),after=model.services[winner(after)])
    return result
