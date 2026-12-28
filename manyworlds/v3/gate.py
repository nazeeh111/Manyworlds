"""Optional incident triage. This is separate from the deletion proof."""
from math import comb, sqrt
from ..model import require
from .model import label

NAMES=("peak","lead","leading_traces","rest_traces","strongest","dispersion",
       "safe_depth","survival_8","survival_16","survival_24","survival_32","survival_40")


def vector(rows,base,counts):
    n=len(rows)
    require(n==48,"gate is calibrated only for 48 traces")
    c=label(base)
    if c is None:
        return [0.0]*len(NAMES)
    votes=[w[2] for w in rows if w is not None and w[0]==c]
    nonzero=len(rows)-rows.count(None)
    gap=base[c]-max(v for j,v in enumerate(base) if j!=c)
    safe=next(d for d,mass in enumerate(counts[c]) if mass<comb(n,d))-1
    dispersion=sqrt(sum((v-sum(votes)/len(votes))**2 for v in votes)/len(votes))
    return [base[c],gap,len(votes),nonzero-len(votes),max(votes),dispersion,safe,
            *[counts[c][k]/comb(n,k) for k in (8,16,24,32,40)]]


def linear(x,fit):
    return fit["offset"]+sum((x[i]-mu)*weight for i,(mu,weight) in enumerate(zip(fit["mean"],fit["beta"],strict=True)))


def values(x,fits):
    return dict(peak=x[0],lead=x[1],survive=x[9],
                local=linear(x,fits["local"]),spectrum=linear(x,fits["spectrum"]))


def decisions(model,gate,x):
    require(gate["model"]==model.fingerprint and gate["features"]==list(NAMES),"gate binding")
    scores=values(x,gate["fits"])
    supported=x[0]>0
    return dict(always=supported,stable=supported and x[6]>=2,
                **{k:supported and v>gate["thresholds"][k] for k,v in scores.items()})
