"""Sharp bounds under a specified loss histogram and equal trace marginals.

A column represents a deletion pattern up to permutations of identical ballots.
We keep a basis of columns, never a table of all 2^n assignments. The pricing
step replaces polynomial counts by minimum additive costs. Optimality can be
checked without this solver or any of its pivot history. See check_dependence.py.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from math import comb

from ..model import require,uint,digest
from .model import label


class WorkLimit(Exception):
    pass


def improve(table,key,value):
    if key not in table or value<table[key]:
        table[key]=value


class Pricing:
    """Optimize an additive deletion cost for both outcomes and every size."""

    def __init__(self,model,rows):
        self.model=model
        self.winner=label(model.scores(rows))
        self.n=len(rows)
        self.stride=len(model.services)+1
        grouped=Counter(rows)
        self.types=sorted(grouped,key=lambda r:(r[0],r[1],-r[2]) if r else (self.stride,0,0))
        self.sizes=[grouped[r] for r in self.types]
        self.free=grouped[None]
        self.groups=defaultdict(list)
        for i,r in enumerate(self.types):
            if r:
                self.groups[r[:2]].append((i,r[2],grouped[r]))

    def decode(self,code):
        # Six bits per distinct ballot type. At most 48 observations.
        return [(code>>(6*i))&63 for i in range(len(self.types))]

    def optimal(self,prices):
        board={(0,0):(0,0)}
        for (service,channel),types in self.groups.items():
            # The number kept so far determines how many top slots are free.
            channel_cost={(0,0):(0,0)}
            processed=0
            for j,weight,size in types:
                nxt={}
                for (k,score),(amount,code) in channel_cost.items():
                    left=max(0,self.model.rank-processed+k)
                    for z in range(size+1):
                        key=k+z,score+min(size-z,left)*weight
                        improve(nxt,key,(amount+prices[j]*z,code|(z<<(6*j))))
                processed+=size
                channel_cost=nxt
            nxt={}
            for (k,lead),(amount,code) in board.items():
                for (u,score),(value,bits) in channel_cost.items():
                    key=score*self.stride+len(self.model.services)-service if score else 0
                    improve(nxt,(k+u,max(key,lead)),(amount+value,code|bits))
            board=nxt
        # Resolve labels *before* filling arbitrary non-voting positions.
        result={}
        for (k,key),pair in board.items():
            winner=len(self.model.services)-key%self.stride if key else None
            improve(result,(k,int(winner!=self.winner)),pair)
        if not self.free:
            return result
        ans={}
        shift=6*(len(self.types)-1)
        for (k,flip),(cost,bits) in result.items():
            for z in range(self.free+1):
                improve(ans,(k+z,flip),(cost,bits|(z<<shift)))
        return ans


def start(pricing,p):
    """One deletion vector at each k. Artificial singleton rows cover residuals."""
    n=pricing.n
    sizes=pricing.sizes
    g=len(sizes)-1
    dimension=n+1+g
    numerator,denominator=p.as_integer_ratio()
    normalizer=denominator**n
    totals=[comb(n,k)*numerator**k*(denominator-numerator)**(n-k) for k in range(n+1)]
    columns=[]
    for k in range(n+1):
        left=k
        drop=[]
        for size in reversed(sizes):
            drop.append(min(size,left))
            left-=drop[-1]
        drop.reverse()
        alive=[r for r,size,z in zip(pricing.types,sizes,drop) for _ in range(size-z)]
        flip=int(label(pricing.model.scores(alive))!=pricing.winner)
        columns.append((k,drop,flip))
    # Each row holds the scaled inverse of the current basis, then the
    # corresponding basic mass times the common probability denominator.
    basis=[[int(i==j) for j in range(dimension)]+[totals[i]] for i in range(n+1)]
    for j in range(g):
        row=[-d[j] for k,d,f in columns]+[int(i==j) for i in range(g)]
        need=sizes[j]*numerator*denominator**(n-1)+sum(a*b for a,b in zip(totals,row))
        row.append(need)
        basis.append([-x for x in row] if need<0 else row)
    return basis,columns+[None]*g,normalizer,totals


def pivot_index(basis,direction):
    """Lexicographic ratio test. Last marginal equations get priority in ties."""
    chosen=None
    for j,x in enumerate(direction):
        if x<=0:
            continue
        if chosen is not None:
            y=direction[chosen]
            for a,b in zip(reversed(basis[j]),reversed(basis[chosen])):
                if a*y!=b*x:
                    break
            if a*y>=b*x:
                continue
        chosen=j
    require(chosen is not None,"unbounded mass")
    return chosen


def optimize(pricing,p,direction,limit):
    n=pricing.n
    basis,columns,total,masses=start(pricing,p)
    phase=True
    scale=1
    steps=0
    while True:
        objective=[-int(v is None) if phase else direction*v[2] for v in columns]
        paid=[(x,row) for x,row in zip(objective,basis) if x]
        dual=[sum(coef*r[j] for coef,r in paid) for j in range(len(basis))]
        # The final group constraint is implied by the histogram and all
        # preceding marginals. Its price can be fixed to zero.
        prices=dual[n+1:]+[0]
        table=pricing.optimal(prices)
        gain,k,bits,flip=max((((0 if phase else direction*f*scale)-dual[k]-cost)*masses[k],k,bits,f)
                              for (k,f),(cost,bits) in table.items())
        if gain<=0:
            if phase:
                # For 0 < p < 1 the independent law has full support.
                # Hence a feasible phase-I optimum has no artificial columns.
                require(None not in columns,"artificial variable remains")
                phase=False
                continue
            break
        if steps>=limit:
            raise WorkLimit()
        drop=pricing.decode(bits)
        chosen=[(n+1+i,d) for i,d in enumerate(drop[:-1]) if d]
        vals=[r[k]+sum(r[i]*d for i,d in chosen) for r in basis]
        pivot=pivot_index(basis,vals)
        lead=basis[pivot]
        factor=vals[pivot]
        # Fraction-free basis update. All numerators share one determinant.
        for i,v in enumerate(vals):
            if i!=pivot:
                if v:
                    basis[i]=[(factor*a-v*b)//scale for a,b in zip(basis[i],lead)]
                elif scale!=factor:
                    basis[i]=[factor*a//scale for a in basis[i]]
        columns[pivot]=(k,drop,flip)
        scale=factor
        steps+=1
    atoms=[[v[1],r[-1]] for v,r in zip(columns,basis) if r[-1]]
    changed=sum(v[2]*r[-1] for v,r in zip(columns,basis))
    require(sum(x[1] for x in atoms)==total*scale and all(x[1]>0 for x in atoms),"invalid basis")
    return dict(rate=str(Fraction(changed,total*scale)),denominator=total*scale,atoms=atoms,
                scale=scale,by_size=dual[:n+1],prices=prices,pivots=steps)


def bounds(model,rows,source,loss=Fraction(19,100),limit=4000):
    """Return primal and dual certificates for two exact extrema, or unresolved."""
    require(uint(limit,2**31-1),"invalid step limit")
    p=Fraction(loss)
    require(0<p<1 and p.denominator<=1000000,"expected an interior rational rate with denominator <= 1000000")
    base=dict(format="manyworlds-dependence/1",model=model.fingerprint,
              source=source,ballots=digest(rows),loss=str(p),size=len(rows))
    if len(rows)>48:
        return dict(base,status="unresolved",reason="at most 48 observations")
    pr=Pricing(model,rows)
    if pr.winner is None:
        return dict(base,status="unresolved",reason="no positive evidence")
    try:
        high=optimize(pr,p,1,limit)
        low=optimize(pr,p,-1,limit)
    except WorkLimit:
        return dict(base,status="unresolved",reason="pivot limit")
    return dict(base,status="complete",types=[list(r) if r else None for r in pr.types],
                sizes=pr.sizes,diagnosis=model.services[pr.winner],upper=high,lower=low)
