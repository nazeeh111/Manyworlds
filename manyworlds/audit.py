"""Exact shared-state search with a cheap, one-sided first pass."""
from .model import digest, require, scores, uint, winner

DEFAULT_LIMIT = 2_000_000


def defeats(challenger, incumbent, gap):
    return gap > 0 or (gap == 0 and challenger < incumbent)


def branch_cost(length, rank, budget):
    """An upper bound on transition attempts, reservable before allocating."""
    return 3*(rank+1)*sum(min(i,budget)+1 for i in range(length))


def join(votes, order, w, c, rank, budget):
    """Maximum c-w margin at every exact deletion count in the active prefix.

    Keep the strongest partial path at each (number removed, c slots used).
    An integer mask records a path attaining the margin. Votes outside the
    active prefix can fill c slots but never have to be deleted.
    """
    active = set(order)
    outside = sorted((v[c] for i,v in enumerate(votes) if i not in active), reverse=True)
    prev = {(0,0):(0,0)}
    for j in range(1,rank+1):
        value = outside[j-1] if j<=len(outside) else 0
        prev[0,j] = (prev[0,j-1][0]+value,0)
    arcs = merges = 0
    for pos,idx in enumerate(order):
        x,y = votes[idx][w],votes[idx][c]
        nxt = {}
        def relax(key, value, mask):
            nonlocal arcs,merges
            arcs += 1
            current = nxt.get(key)
            if current is not None:
                merges += 1
                if value<=current[0]:
                    return
            nxt[key] = (value,mask)

        for (d,j),(gap,mask) in prev.items():
            keep = gap-(x if pos-d < rank else 0)
            relax((d,j),keep,mask)
            if j<rank:
                relax((d,j+1),keep+y,mask)
            if d<budget:
                relax((d+1,j),gap,mask | (1<<pos))
        prev = nxt
    result = []
    for d in range(min(budget,len(order))+1):
        gap,mask = prev[d,rank]
        result.append((gap,[idx for i,idx in enumerate(order) if mask>>i & 1]))
    return result,arcs,merges


def solve(votes, rank, classes, budget, limit=DEFAULT_LIMIT):
    """Inputs are validated nonnegative rows, in a fixed class order."""
    require(uint(budget,2**31-1) and uint(limit,2**63-1), "invalid budget or transition limit")
    n = len(votes)
    cap = min(budget,n)
    full = scores(votes,rank,classes)
    w = winner(full)
    order = sorted(range(n),key=lambda i:-votes[i][w])[:rank+cap]
    order = [i for i in order if votes[i][w]>0]
    stats = {"transitions":0,"merges":0,"dp_rivals":0,"reserved":0,"prefix":len(order)}
    def lower(d):
        return sum(votes[i][w] for i in order[d:d+rank])
    def needs(d):
        floor = lower(d)
        return [c for c,z in enumerate(full) if c!=w and defeats(c,w,z-floor)]
    def finish(status, through, removed=(), exact=None):
        removed = sorted(removed)
        after = None
        if removed:
            discard = set(removed)
            after = scores([v for i,v in enumerate(votes) if i not in discard],rank,classes)
            if winner(after)==w:
                raise ArithmeticError("witness failed replay")
        hard = needs(through)
        return {"status":status,"winner":w,"scores":list(full),"through":through,
                "removed":removed,"after":list(after) if after else None,
                "floor":lower(through),
                "tight":[[c,max(g for g,_ in exact[c][:through+1])] for c in hard],
                "work":stats}

    if not needs(cap):
        return finish("stable",cap)
    # Earliest possible failure of the cheap proof, using monotonicity.
    lo, hi = 0,cap
    while lo+1<hi:
        mid = (lo+hi)//2
        if needs(mid):
            hi = mid
        else:
            lo = mid
    # A matching attack at the first open depth is already minimum.
    prefix = set(order[:hi])
    trial = scores([v for i,v in enumerate(votes) if i not in prefix],rank,classes)
    if winner(trial)!=w:
        return finish("flip",lo,prefix)
    exact = {}
    best = None
    for c in needs(cap):
        cost = branch_cost(len(order),rank,cap)
        if stats["reserved"]+cost > limit:
            return finish("unresolved",lo)
        stats["reserved"] += cost
        exact[c],arcs,merges = join(votes,order,w,c,rank,cap)
        stats["transitions"] += arcs
        stats["merges"] += merges
        stats["dp_rivals"] += 1
        for d,(gap,removed) in enumerate(exact[c]):
            if defeats(c,w,gap):
                if d==hi:
                    return finish("flip",lo,removed)
                if best is None or d<len(best):
                    best = removed
                break
    if best is not None:
        return finish("flip",len(best)-1,best,exact)
    return finish("stable",cap,exact=exact)


def audit(model, observations, budget=2, limit=DEFAULT_LIMIT):
    ids,rows = model.encode(observations)
    result = solve(rows,model.rank,len(model.services),budget,limit)
    w = result["winner"]
    # Status, witness and proof are independently checkable. Instrumentation
    # stays outside the certificate.
    return {"format":"manyworlds-proof/1", "model":model.fingerprint,
            "input":digest(observations), "budget":budget, "effective_budget":min(budget,len(rows)),
            "diagnosis":model.services[w], "scores":result["scores"],
            "status":result["status"],"stable_through":result["through"],
            "floor":result["floor"], "tight":result["tight"],
            "delete":[ids[i] for i in result["removed"]],
            "after_scores":result["after"],
            "new_diagnosis":None if result["after"] is None else model.services[winner(result["after"])]}
