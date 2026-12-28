"""Supplementary Z3 check of minimum distances and unattainable targets.

Explicit rank-window sums over Booleans. No dependency on the deletion
cut algorithm or on the counter's distributions.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import check_v3
from experiments.io import read,write
from manyworlds.model import require
from .capture import stream,ARMS
from .trial import RUN,WEIGHTS


def add(items):
    return "(+ 0 "+" ".join(items)+")" if items else "0"


def encode(m,obs,data):
    votes=[check_v3.cast(m,x) for x in obs]
    n=len(votes)
    c=len(m["services"])
    rank=m["rank"]
    lines=["(set-logic QF_LIA)","(set-option :timeout 25000)"]
    expected=[]
    def definition(q,value):
        lines.append(f"(define-fun {q} () Int {value})")
    for i in range(n):
        lines.append(f"(declare-const d{i} Bool)")
    definition("gone",add([f"(ite d{i} 1 0)" for i in range(n)]))
    for s in range(c):
        parts=[]
        for h in range(3):
            seq=sorted([(a[2],i) for i,a in enumerate(votes) if a and a[:2]==(s,h)],reverse=True)
            terms=[]
            before=[]
            for v,j in seq:
                present=f"(not d{j})"
                if len(before)>=rank:
                    present=f"(and {present} (< {add(before)} {rank}))"
                terms.append(f"(ite {present} {v} 0)")
                before.append(f"(ite d{j} 0 1)")
            q=f"s{s}h{h}"
            definition(q,add(terms))
            parts.append(q)
        expr=parts[0]
        for k in (1,2):
            expr=f"(ite (> {expr} {parts[k]}) {expr} {parts[k]})"
        definition("v"+str(s),expr)
    for s,d in enumerate(data["distances"]):
        if s==c:
            win=[f"(= v{j} 0)" for j in range(c)]
        else:
            win=[f"(> v{s} 0)"]+[f"({'>' if j<s else '>='} v{s} v{j})" for j in range(c) if j!=s]
        lines.extend(["(push)", "(assert (and "+" ".join(win)+"))"])
        if d is None:
            lines.append("(check-sat)")
            expected.append("unsat")
        else:
            lines.extend(["(push)",f"(assert (< gone {d}))","(check-sat)","(pop)"])
            expected.append("unsat")
            chosen=data["targets"][s]
            require(len(chosen)==d,"witness length")
            selected=[f"d{i}" if i in chosen else f"(not d{i})" for i in range(n)]
            lines.extend(["(assert (and "+" ".join(selected)+"))","(check-sat)"])
            expected.append("sat")
        lines.append("(pop)")
    return "\n".join(lines)+"\n",expected


def run(z3,root,step,start):
    version=subprocess.check_output([z3,"--version"],text=True).strip()
    out=root/"z3"
    out.mkdir(parents=True,exist_ok=True)
    spec=read(WEIGHTS)
    for i,row in enumerate(stream("test")):
        if i%step!=start:
            continue
        path=out/(row["id"]+".json")
        other=root/"extended"/path.name
        if not other.exists():
            continue
        data=read(other)
        results={}
        for a in ARMS:
            body,expected=encode(spec,row["arms"][a],data["arms"][a])
            results[a]=dict(hash=hashlib.sha256(body.encode()).hexdigest(),answers=expected)
            if not path.exists():
                p=subprocess.run([z3,"-in"],input=body,text=True,capture_output=True,timeout=180)
                require(p.returncode==0 and not p.stderr and p.stdout.split()==expected,
                        f"unexpected answer on {path.stem} {a}: {p.stdout[:240]} {p.stderr[:150]}")
        record=dict(id=row["id"],version=version,arms=results)
        if path.exists():
            require(record==read(path),"stale Z3 check")
        else:
            tmp=path.with_suffix(".partial")
            write(tmp,record)
            tmp.replace(path)
        if (i-start)%(step*48)==0:
            print(row["id"],version,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--z3",type=Path,required=True)
    p.add_argument("--out",type=Path,default=RUN)
    p.add_argument("--step",type=int,default=1)
    p.add_argument("--start",type=int,default=0)
    x=p.parse_args()
    if not 0<=x.start<x.step:
        p.error("bad shard")
    run(x.z3,x.out,x.step,x.start)
