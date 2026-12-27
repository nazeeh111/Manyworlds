"""Timing and raw replay bridges for the v2 three-channel trial."""
import ctypes as ct
import itertools
import random
import statistics

import check_v2
from experiments.native import D, Fresh, I, L, P, Q, build, count, typed

MODES=("batch","support_batch","early","bounded_batch","bounded_branch")


def parameters(model,rows):
    n,h,c,r=len(rows),model.width,len(model.services),model.rank
    if n>64 or h not in (1,3) or not 2<=c<=64 or not 1<=r<=64:
        raise ValueError("outside v2 native limits")
    for row in rows:
        if (len(row)!=h*c or any(type(z) is not int or not 0<=z<=4095 for z in row)
                or any(sum(bool(z) for z in row[j:j+h])>1 for j in range(0,h*c,h))):
            raise ValueError("a trace must have one or zero active channels per service")
    return typed(I,itertools.chain.from_iterable(rows)),n,c,h,r


class Kernel:
    def __init__(self):
        lib=build("waves")
        self.matrix=lib.mw2_worlds
        self.matrix.argtypes=[P,I,I,I,I,P]
        self.matrix.restype=None
        self.bench=lib.mw2_bench
        self.bench.argtypes=[P,I,I,I,I,I,I,P,ct.POINTER(D)]
        self.bench.restype=I

    def worlds(self,model,rows):
        z=(I*(count(len(rows))*len(model.services)))()
        self.matrix(*parameters(model,rows),z)
        return z

    def time(self,model,rows,answer,reps=48,rounds=5):
        if not (1<=reps<=100000 and 1<=rounds<=1000):
            raise ValueError("invalid repetitions")
        args=parameters(model,rows)
        val,ns=I(),D()
        randomizer=random.Random(1932+len(rows)+sum(sum(r) for r in rows))
        result={k:[] for k in MODES}
        for iteration in range(rounds+1):
            order=list(range(len(MODES)))
            randomizer.shuffle(order)
            for mode in order:
                n=reps if iteration else 1
                checksum=self.bench(*args,mode,n,ct.byref(val),ct.byref(ns))
                if val.value!=answer or checksum!=n*answer:
                    raise AssertionError((MODES[mode],val.value,answer))
                if iteration:
                    result[MODES[mode]].append(ns.value)
        return {k:round(statistics.median(v),2) for k,v in result.items()}


class Reference(Fresh):
    def __init__(self):
        lib=build("reference2")
        self.forward=lib.independent_replay
        self.forward.argtypes=[I,I,I,Q,P,P,Q,P,P,P]
        self.forward.restype=L

    def worlds(self,m,obs):
        check_v2.spec(m)
        if len(m["channels"])!=3 or len(obs)>64 or any(x>=2**63 for q in m["cuts_ns"].values() for x in q):
            raise ValueError("raw reference expects the three-channel trial profile")
        # Use the v1 reference's independent OTLP parser and ABI. The
        # translation unit above recomputes v2 channels on each forward pass.
        raw=dict(m,format="manyworlds/1")
        del raw["channels"]
        return super().worlds(raw,obs)


if __name__=="__main__":
    Kernel()
    Reference()
