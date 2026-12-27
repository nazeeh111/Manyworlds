"""Build two distinct translation units, compare only their public outputs."""
import ctypes as ct
import hashlib
import itertools
from pathlib import Path
import random
import statistics
import subprocess
import sys

I,L,D=ct.c_int32,ct.c_int64,ct.c_double
P,Q=ct.POINTER(I),ct.POINTER(L)
MODES=("batched","early","groups","early_bound","groups_bound")


def build(base):
    src=Path(__file__).with_name(base+".cpp")
    folder=Path(".work/native")
    folder.mkdir(exist_ok=True,parents=True)
    lib=folder/(base+"-"+hashlib.sha256(src.read_bytes()).hexdigest()[:16]+(".dylib" if sys.platform=="darwin" else ".so"))
    if not lib.exists():
        subprocess.run(["c++","-O3","-DNDEBUG","-std=c++17","-fPIC","-shared",str(src),"-o",str(lib)],check=True)
    return ct.CDLL(str(lib.resolve()))


def masks(n):
    return itertools.chain([()],itertools.combinations(range(n),1),itertools.combinations(range(n),2))


def typed(kind,seq):
    vals=list(seq)
    return (kind*len(vals))(*vals)


def parameters(votes,classes,rank):
    n=len(votes)
    if not (1<=rank<=64 and 2<=classes<=64 and n<=4096 and
            all(len(v)==classes and all(type(z) is int and 0<=z<=4095 for z in v) for v in votes)):
        raise ValueError("outside native limits")
    return typed(I,itertools.chain.from_iterable(votes)),n,classes,rank


def count(n):
    return 1+n*(n+1)//2


class Kernel:
    def __init__(self):
        lib=build("kernels")
        self.matrix=lib.mw_worlds
        self.matrix.argtypes=[P,I,I,I,P]
        self.matrix.restype=None
        self.bench=lib.mw_bench
        self.bench.argtypes=[P,I,I,I,I,I,P,ct.POINTER(D)]
        self.bench.restype=I

    def worlds(self,rows,classes,rank):
        out=(I*(classes*count(len(rows))))()
        self.matrix(*parameters(rows,classes,rank),out)
        return out

    def time(self,rows,classes,rank,answer,reps=60,rounds=5):
        args=parameters(rows,classes,rank)
        val,ns=I(),D()
        times={s:[] for s in MODES}
        rng=random.Random(134+len(rows)+sum(sum(r) for r in rows))
        for j in range(rounds+1):
            modes=list(range(len(MODES)))
            rng.shuffle(modes)
            for mode in modes:
                amount=reps if j else 1
                total=self.bench(*args,mode,amount,ct.byref(val),ct.byref(ns))
                if val.value!=answer or total!=amount*answer:
                    raise AssertionError((MODES[mode],val.value,answer))
                if j:
                    times[MODES[mode]].append(ns.value)
        return {key:round(statistics.median(values),2) for key,values in times.items()}


class Fresh:
    def __init__(self):
        lib=build("fresh")
        self.forward=lib.independent_replay
        self.forward.argtypes=[I,I,I,Q,P,P,Q,P,P,P]
        self.forward.restype=L

    def worlds(self,m,observations):
        import checker
        checker.validate_weights(m)
        checker.validate_observations(observations)
        names=m["services"]
        c,n=len(names),len(observations)
        if n>4096:
            raise ValueError("native matrix too large")
        host={name:i for i,name in enumerate(names)}
        host["gateway"]=c
        spans,logs,si,li=[],[],[0],[0]
        for obs in observations:
            for group in obs["traces"]["resourceSpans"]:
                number=host.get(checker.service(group),-1)
                for scope in group["scopeSpans"]:
                    for s in scope["spans"]:
                        start=int(s["startTimeUnixNano"])
                        end=int(s["endTimeUnixNano"])
                        if end>=2**63:
                            raise ValueError("native replay supports signed 64-bit timestamps")
                        spans.extend((number,start,end,s.get("status",{}).get("code",0)))
            for group in obs["logs"]["resourceLogs"]:
                number=host.get(checker.service(group),-1)
                for scope in group["scopeLogs"]:
                    for record in scope["logRecords"]:
                        logs.extend((number,record.get("severityNumber",0)))
            si.append(len(spans)//4)
            li.append(len(logs)//2)
        cuts=typed(L,itertools.chain.from_iterable(m["cuts_ns"][s] for s in names))
        out=(I*(c*count(n)))()
        visits=self.forward(n,c,m["rank"],cuts,typed(I,m["votes"]),typed(I,si),typed(L,spans),
                            typed(I,li),typed(I,logs),out)
        if visits!=n+n*(n-1)+n*(n-1)*(n-2)//2:
            raise AssertionError("incomplete native replay")
        return out,visits


if __name__=="__main__":
    print(Kernel().time([[4,0],[3,0],[0,2]],2,2,2))
    Fresh()
