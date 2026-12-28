"""Matched microbenchmarks from encoded ballots, with a thread CPU clock."""
import ctypes as ct
import random
import statistics
from time import thread_time_ns as cpu
from experiments.native import build,I,P,D,typed
from manyworlds.model import require
from round2.native import parameters
from .native import dense

METHODS=("batch","support_batch","bounded_batch","bounded_branch","direct_dense","direct_packed")
MODE=(0,1,3,4)


class Clock:
    def __init__(self,batch):
        self.batch=batch
        self.owner=build("owner").mw3_owner
        self.owner.argtypes=[P,I,I,I]
        self.owner.restype=I

    def compare(self,rows,depth,seed,reps=24):
        model=self.batch.model
        require(len(rows)<=64 and len(model.services)==7 and model.rank==5 and
                1<=depth<=3 and 1<=reps<=10000,"native timing profile")
        for item in rows:
            if item is not None:
                s,h,v=item
                require(all(type(x) is int for x in item) and 0<=s<6 and 0<=h<3 and 0<v<64,"native ballot")
        matrix=dense(rows,6)
        args=parameters(model,matrix)
        packed=typed(I,[0 if q is None else ((3+3*q[0]+q[1])<<6)+q[2] for q in rows])
        order=list(range(len(METHODS)))
        times=[[] for _ in order]
        random.Random(seed).shuffle(order)
        ret,wall=I(),D()
        er,tm=ct.byref(ret),ct.byref(wall)
        def timed(mode,n):
            if mode<4:
                st=cpu()
                check=self.batch.kernel.bench(*args,MODE[mode],n,er,tm)
                t=cpu()-st
                require(ret.value==depth,"optimized baseline misclassified")
            else:
                buf=args[0] if mode==4 else packed
                st=cpu()
                check=self.owner(buf,len(rows),mode-4,n)
                t=cpu()-st
            require(check==depth*n,"timed answer mismatch")
            return t/n
        for k in order:
            timed(k,1)
        for j in range(len(order)):
            for k in order[j:]+order[:j]:
                times[k].append(timed(k,reps))
        return {k:round(statistics.median(v),3) for k,v in zip(METHODS,times,strict=True)}
