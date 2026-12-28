"""Bridge the independent OTLP reference and the optimized batched scorer."""
import ctypes as ct
import itertools
from types import SimpleNamespace

import check_v3
from checker import validate_observations,service
from experiments.native import I,L,P,Q,build,typed,count
from round2.native import Kernel


class Dual:
    def __init__(self):
        self.run=build("duality").dual_replay
        self.run.argtypes=[I,I,I,Q,P,P,Q,P,P,P,P]
        self.run.restype=L

    def worlds(self,model,obs):
        check_v3.spec(model)
        validate_observations(obs)
        names=model["services"]
        c,n=len(names),len(obs)
        if n>64 or any(x>=2**63 for cuts in model["cuts_ns"].values() for x in cuts):
            raise ValueError("outside fresh replay limits")
        lookup={k:i for i,k in enumerate(names+["gateway"])}
        spans,logs,si,li=[],[],[0],[0]
        for o in obs:
            for g in o["traces"]["resourceSpans"]:
                for scope in g["scopeSpans"]:
                    for span in scope["spans"]:
                        start=int(span["startTimeUnixNano"])
                        end=int(span["endTimeUnixNano"])
                        if end>=2**63:
                            raise ValueError("timestamp outside exact native range")
                        spans.extend((lookup.get(service(g),-1),start,end,span.get("status",{}).get("code",0)))
            for g in o["logs"]["resourceLogs"]:
                for scope in g["scopeLogs"]:
                    for row in scope["logRecords"]:
                        logs.extend((lookup.get(service(g),-1),row.get("severityNumber",0)))
            si.append(len(spans)//4)
            li.append(len(logs)//2)
        cuts=typed(L,itertools.chain.from_iterable(model["cuts_ns"][k] for k in names))
        front=(I*(c*count(n)))()
        back=(I*len(front))()
        visits=self.run(n,c,model["rank"],cuts,typed(I,model["votes"]),typed(I,si),typed(L,spans),
                        typed(I,li),typed(I,logs),front,back)
        if visits!=n*count(n):
            raise ValueError("incomplete independent traversal")
        return front,back,visits


def dense(rows,c):
    out=[]
    for r in rows:
        x=[0]*((c+1)*3)
        if r:
            s,h,v=r
            x[3*(s+1)+h]=v
        out.append(tuple(x))
    return out


class Batch:
    """Tie-priority zero sentinel makes no support a separate result."""
    def __init__(self,m):
        self.model=SimpleNamespace(services=(None,)+m.services,width=3,rank=m.rank)
        self.c=len(m.services)
        self.kernel=Kernel()

    def worlds(self,rows):
        matrix=self.kernel.worlds(self.model,dense(rows,self.c))
        scores=[]
        width=self.c+1
        for i in range(0,len(matrix),width):
            scores.extend(matrix[i+1:i+width])
        return scores

    def time(self,rows,depth,reps=32,rounds=5):
        return self.kernel.time(self.model,dense(rows,self.c),depth,reps,rounds)
