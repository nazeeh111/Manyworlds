"""Minimum-byte trace archives that tolerate arbitrary partial restoration.

For every original deletion D, the archive and every superset of it must
produce the full world's winner on removal of D. A positive winning score
must remain positive. See docs/restore.md for the equivalence and proof.
"""
from itertools import combinations

from ..model import require, uint, winner, wire_size
from ..retention import pack

DEFAULT_NODES=50000
DEFAULT_TERMS=100000


def bits(mask):
    while mask:
        bit=mask & -mask
        yield bit
        mask^=bit


def indices(mask):
    return [b.bit_length()-1 for b in bits(mask)]


def top(order, keep, rank):
    score=0
    for value,bit in order:
        if bit & keep:
            score+=value
            rank-=1
            if rank==0:
                break
    return score


class Limit(Exception):
    pass


class Problem:
    def __init__(self, model, rows, sizes, budget):
        require(uint(budget,2),"the byte optimizer supports budgets 0, 1 or 2")
        require(len(rows)==len(sizes) and all(uint(v,2**63-1) and v for v in sizes),"invalid trace sizes")
        self.all=(1<<len(rows))-1
        self.rank=model.rank
        self.budget=budget
        self.sizes={1<<i:s for i,s in enumerate(sizes)}
        self.orders=[]
        self.support=[]
        self.counters={"worlds":0,"terms":0,"nodes":0}
        for c in range(len(model.services)):
            channels=[]
            mask=0
            for h in range(c*model.width,(c+1)*model.width):
                order=sorted(((r[h],1<<i) for i,r in enumerate(rows) if r[h]),reverse=True)
                for _,bit in order:
                    mask|=bit
                channels.append(order)
            self.orders.append(channels)
            self.support.append(mask)
        self.memo=[{} for _ in self.orders]

    def cost(self,mask):
        return sum(self.sizes[b] for b in bits(mask))

    def score(self,c,available):
        key=available & self.support[c]
        memo=self.memo[c]
        if key not in memo:
            memo[key]=max(top(seq,key,self.rank) for seq in self.orders[c])
        return memo[key]

    def projection(self,classes=None):
        kept=0
        for c in (range(len(self.orders)) if classes is None else classes):
            for seq in self.orders[c]:
                for _,b in seq[:self.rank+self.budget]:
                    kept|=b
        return kept

    def worlds(self):
        # Any extension missing the current winner's support leaves it
        # in front. Its constraint is implied by this prefix's constraint.
        current={0}
        for k in range(self.budget+1):
            upcoming=set()
            for removed in sorted(current):
                keep=self.all ^ removed
                scores=[self.score(c,keep) for c in range(len(self.orders))]
                w=winner(scores)
                self.counters["worlds"]+=1
                yield w,removed,scores
                if k<self.budget:
                    for b in bits(self.support[w] & keep):
                        upcoming.add(removed|b)
            current=upcoming

    def constraints(self,limit):
        bounds={}
        leaders=set()
        def record(w,d,t,required):
            self.counters["terms"]+=1
            if self.counters["terms"]>limit:
                raise Limit
            key=(w,d,t)
            if required>bounds.get(key,0) and self.score(w,t)<required:
                bounds[key]=required
        for w,removed,scores in self.worlds():
            leaders.add(w)
            support=self.support[w]
            d=removed & support
            left=self.all ^ removed
            if scores[w]:
                record(w,d,0,1)
            for c,channels in enumerate(self.orders):
                if c==w:
                    continue
                for order in channels:
                    outside=left & ~support
                    baseline=top(order,outside,self.rank)
                    record(w,d,0,baseline+int(c<w))
                    # Challenger-only rows can always be restored together.
                    # Enumerate just its possible shared top-r contributors.
                    shared=[]
                    count=0
                    for value,b in order:
                        if not b & left:
                            continue
                        if b & support:
                            shared.append(b)
                        else:
                            count+=1
                            if count==self.rank:
                                break
                    for n in range(1,min(self.rank,len(shared))+1):
                        for extra in combinations(shared,n):
                            restored=sum(extra)
                            strength=top(order,outside|restored,self.rank)
                            record(w,d,restored,strength+int(c<w))
        self.leaders=leaders
        # A stronger constraint with fewer forced restorations and the same
        # missing support implies one with a lower threshold.
        self.rules=[(w,d,t,v) for (w,d,t),v in bounds.items()
                    if t==0 or v>bounds.get((w,d,0),0)]
        self.rules.sort(key=lambda x:(-x[3],-x[1].bit_count(),x[2].bit_count(),x))
        self.counters["constraints"]=len(self.rules)

    def violation(self,archive):
        for w,d,t,value in self.rules:
            if self.score(w,(archive & ~d)|t)<value:
                return w,d,t,value
        return None

    def minimize(self,limit):
        # Warm start using a guaranteed feasible score projection.
        self.best=self.projection(self.leaders)
        for b in sorted(bits(self.best),key=lambda b:(-self.sizes[b],b)):
            if self.violation(self.best ^ b) is None:
                self.best^=b
        self.upper=self.cost(self.best)
        useful=0
        for w in self.leaders:
            useful|=self.support[w]

        def visit(archive,available,cost):
            if cost>=self.upper:
                return
            if self.counters["nodes"]>=limit:
                raise Limit
            self.counters["nodes"]+=1
            missing=self.violation(archive)
            if missing is None:
                self.best=archive
                self.upper=cost
                return
            w,d,t,required=missing
            mandatory=(archive & ~d)|t
            possible=available & self.support[w] & ~(d|t)
            options={}
            lower=self.upper
            for seq in self.orders[w]:
                if top(seq,possible|mandatory,self.rank)<required:
                    continue
                # Lower bound on bytes: the minimum number of additions,
                # even at maximum strength, times the cheapest eligible costs.
                highest=mandatory
                need=0
                costs=[]
                for value,b in seq:
                    if b & possible:
                        if top(seq,highest,self.rank)<required:
                            highest|=b
                            need+=1
                        options[b]=value
                        costs.append(self.sizes[b])
                lower=min(lower,sum(sorted(costs)[:need]))
            if cost+lower>=self.upper:
                return
            # Partition all feasible extensions by their first new trace
            # that can help this unsatisfied rule. The order affects speed only.
            for b in sorted(options,key=lambda b:(-options[b]/self.sizes[b],b)):
                available^=b
                visit(archive|b,available,cost+self.sizes[b])
        visit(0,useful,0)


def optimize(model,rows,sizes,budget=2,nodes=DEFAULT_NODES,terms=DEFAULT_TERMS):
    require(uint(nodes,2**63-1) and uint(terms,2**63-1),"invalid archive work limit")
    p=Problem(model,rows,sizes,budget)
    p.best=p.projection()
    optimal=False
    try:
        if p.all.bit_count()>128:
            raise Limit
        p.constraints(terms)
        p.minimize(nodes)
        optimal=True
    except Limit:
        # Exhausting a resource limit can lose optimality, never fidelity.
        pass
    return indices(p.best),{"optimal":optimal,"certified_through":budget,"work":p.counters}


def capped(model,rows,sizes,cap,budget=2,exact=None,nodes=DEFAULT_NODES,terms=DEFAULT_TERMS):
    require(uint(cap,2**63-1),"invalid byte limit")
    for depth in range(budget,-1,-1):
        kept,info=exact if depth==budget and exact is not None else optimize(model,rows,sizes,depth,nodes,terms)
        if sum(sizes[i] for i in kept)<=cap:
            # Restoring any extra trace is sound. Spend spare capacity on
            # strong votes in case of deeper loss than the certified depth.
            extra=[i for i in range(len(rows)) if i not in kept]
            extra.sort(key=lambda i:(-max(rows[i]),sizes[i],i))
            return pack(kept+extra,sizes,cap),{"optimal":False,"certified_through":depth}
    order=sorted(range(len(rows)),key=lambda i:(-max(rows[i]),sizes[i],i))
    return pack(order,sizes,cap),{"optimal":False,"certified_through":None}


def retain(model,obs,budget=2,cap=None,nodes=DEFAULT_NODES,terms=DEFAULT_TERMS):
    ids,rows=model.encode(obs)
    sizes=[wire_size(o) for o in obs]
    best=optimize(model,rows,sizes,budget,nodes,terms)
    kept,info=best if cap is None else capped(model,rows,sizes,cap,budget,best,nodes,terms)
    info.update(trace_ids=[ids[i] for i in kept],bytes=sum(sizes[i] for i in kept),input_bytes=sum(sizes),
                model=model.fingerprint,budget=budget,cap=cap)
    return [obs[i] for i in kept],info
