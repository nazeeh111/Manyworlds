"""Prospective sensitivity to common causes at matched per-trace loss probability."""
import argparse
import ctypes as ct
from fractions import Fraction
from hashlib import sha256
from itertools import chain
from pathlib import Path
from time import thread_time_ns as cpu

import check_v3
from experiments.capture import ROUTES
from experiments.io import read,write,sha,stream
from experiments.native import I,P,build,typed
from manyworlds.model import records,require,canonical,digest
from manyworlds.v3 import Model,label,spectrum
from manyworlds.v3.count import probability
from manyworlds.v3.outages import diagram,distribution,group_paths,probabilities
from .trial import RUN,FOLDER,WEIGHTS

RATE=Fraction(19,100)


def blocks(obs):
    result={"route/"+r:[] for r in sorted(ROUTES)}
    result.update({"batch/"+str(i):list(range(4*i,4*i+4)) for i in range(12)})
    for i,unit in enumerate(obs):
        route=next(span["name"] for service,span in records(unit["traces"],"traces") if service=="gateway")
        result["route/"+route].append(i)
    require(len(result)==18 and all(sum(j in a for a in result.values())==2 for j in range(48)),"group cover")
    return result


class Enumerate:
    def __init__(self):
        self.check=build("groupcheck").check_groups
        self.check.argtypes=[P,P,P,I,I,P,P,P]
        self.check.restype=I

    def run(self,m,obs,groups,g):
        require(len(obs)==48 and len(m["services"])==6 and m["rank"]==5 and len(groups)==18,"trial profile")
        data=[]
        for unit in obs:
            row=check_v3.cast(m,unit)
            data.extend((3*row[0]+row[1],row[2]) if row else (0,0))
        routes=[sorted(ROUTES).index(next(t["name"] for s,t in
                        check_v3_records(o) if s=="gateway")) for o in obs]
        masks=[(1<<routes[i])|(1<<(6+i//4)) for i in range(48)]
        require(masks==[sum(1<<j for j,a in enumerate(groups.values()) if i in a) for i in range(48)],"group mask")
        words=typed(I,chain.from_iterable(g["nodes"]))
        z,a,b=(I*133)(),(I*49)(),(I*91)()
        err=self.check(typed(I,data),typed(I,masks),words,g["root"],len(g["nodes"]),z,a,b)
        require(err==0,f"assignment disagreement at {err-1}")
        return tuple([x[j*n:(j+1)*n] for j in range(7)] for x,n in ((z,19),(a,7),(b,13)))


def check_v3_records(unit):
    from checker import service
    for g in unit["traces"]["resourceSpans"]:
        for scope in g["scopeSpans"]:
            for span in scope["spans"]:
                yield service(g),span


def analyze(spec,model,obs,ref):
    groups=blocks(obs)
    _,rows=model.encode(obs)
    start=cpu()
    graph=diagram(model,rows,groups)
    require(graph["status"]=="complete","unresolved group diagram")
    counts=distribution(graph)
    paths=group_paths(graph)
    dt=cpu()-start
    tic=cpu()
    all_counts,route,batch=ref.run(spec,obs,groups,graph)
    brute=cpu()-tic
    require(all_counts==counts,"graph coefficients")
    for t,seq in enumerate(counts):
        d=next((k for k,mass in enumerate(seq) if mass),None)
        if d is None:
            require(paths[t] is None,"unattainable path")
        else:
            require(len(paths[t])==d,"not minimum")
            omit=set(chain.from_iterable(groups[k] for k in paths[t]))
            target=label(model.scores([x for j,x in enumerate(rows) if j not in omit]))
            require(target==(t if t<6 else None),"bad group path")
    alone=spectrum(model,rows)["counts"]
    laws={}
    for key,scheme,rates in (("both",counts,(Fraction(1,10),)*2),("route",route,(RATE,0)),("batch",batch,(0,RATE))):
        risk=probabilities(graph,{k:rates[0 if i<6 else 1] for i,k in enumerate(groups)})
        require(risk==[probability(q,max(rates)) for q in scheme],"weighted law disagreement")
        laws[key]=risk
    laws["independent"]=[probability(q,RATE) for q in alone]
    require(all(sum(law)==1 for law in laws.values()),"mass")
    return dict(counts=counts,route=route,batch=batch,paths=paths,events=groups,graph=digest(graph),
                nodes=len(graph["nodes"]),work=graph["work"],compile_ns=dt,enumerate_ns=brute,
                probabilities={k:list(map(str,v)) for k,v in laws.items()},
                map_bytes=len(canonical({"incident":digest(obs),"groups":groups})))


def run(folder,out,start,step):
    spec=read(WEIGHTS)
    m=Model.from_dict(spec)
    oracle=Enumerate()
    stamp=dict(model=m.fingerprint,input=sha(folder/"test.jsonl.gz"),code=sha(__file__),
               engine=sha("manyworlds/v3/outages.py"),reference=sha("experiments/groupcheck.cpp"))
    root=out/"outages"
    root.mkdir(exist_ok=True,parents=True)
    for i,(key,obs) in enumerate(stream(folder,"test")):
        if i%step!=start:
            continue
        file=root/(key+".json")
        if file.exists():
            prev=read(file)
            require(prev["id"]==key and prev["stamp"]==stamp,"stale diagram")
            continue
        result=analyze(spec,m,obs,oracle)
        path=file.with_suffix(".partial")
        write(path,dict(id=key,stamp=stamp,**result))
        path.replace(file)
        if (i-start)%(step*24)==0:
            print(key,result["nodes"],result["compile_ns"],result["enumerate_ns"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    p.add_argument("--out",type=Path,default=RUN)
    p.add_argument("--smoke",type=Path)
    a=p.parse_args()
    require(0<=a.start<a.step,"bad allocation")
    if not a.smoke:
        from .freeze import verify
        verify()
    else:
        require(a.smoke.resolve()!=FOLDER.resolve() and a.out.resolve()!=RUN.resolve(),"separate smoke folder")
    run(a.smoke or FOLDER,a.out,a.start,a.step)
