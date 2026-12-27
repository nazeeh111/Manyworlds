"""A second formulation for Z3. Produce SMT-LIB and demand exact answers.

Delete d at most twice, restore arbitrary omitted traces r, and let each
positive surviving vote enter the pool iff fewer than rank stronger votes
survive. Also ask whether a smaller price can hit every verified obstruction.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import shutil
import subprocess

import check_v2
from checker import raw, validate_observations
from experiments.io import read, stream, write
from experiments.smt import add
from .challenge import DATA, RUN, WEIGHTS


def boolean(op,terms):
    if not terms:
        return "true" if op=="and" else "false"
    if len(terms)==1:
        return terms[0]
    return "("+op+" "+" ".join(terms)+")"


def encode(m,obs,case):
    names=m["services"]
    check_v2.spec(m)
    ids=validate_observations(obs)
    n=len(ids)
    rows=[check_v2.ballot(m,x) for x in obs]
    proof=case["proof"]
    archive=case["receipt"]
    if (proof["incident"]!=hashlib.sha256(raw(obs)).hexdigest() or archive["incident"]!=proof["incident"]
            or proof["model"]!=hashlib.sha256(raw(m)).hexdigest() or archive["model"]!=proof["model"]
            or proof["budget"]!=2 or archive["budget"]!=2):
        raise ValueError("SMT instance binding")
    kept=set(archive["kept"])
    pos=[i for i in range(n) if any(v for h,v in rows[i])]
    text=["(set-logic QF_LIA)"]
    expected=[]
    def define(name,sort,value):
        text.append(f"(define-fun {name} () {sort} {value})")
    def query(name,terms,value):
        text.extend(["; "+name,"(push 1)","(assert "+boolean("and",terms)+")","(check-sat)","(pop 1)"])
        expected.append((name,value))
    for i in pos:
        text.append(f"(declare-const d{i} Bool)")
        text.append(f"(declare-const r{i} Bool)")
        define(f"x{i}","Bool",f"(not d{i})")
        define(f"a{i}","Bool",f"x{i}" if i in kept else f"(and x{i} r{i})")
    define("cost","Int",add([f"(ite d{i} 1 0)" for i in pos]))
    for side in ("x","a"):
        for c in range(len(names)):
            best="0"
            for h in range(len(m["channels"])):
                order=sorted((i for i in pos if rows[i][c][0]==h and rows[i][c][1]),
                             key=lambda i:(-rows[i][c][1],i))
                if not order:
                    continue
                terms=[]
                for j,i in enumerate(order):
                    keep=f"{side}{i}"
                    if j>=m["rank"]:
                        preceding=add([f"(ite {side}{p} 1 0)" for p in order[:j]])
                        keep=f"(and {keep} (< {preceding} {m['rank']}))"
                    terms.append(f"(ite {keep} {rows[i][c][1]} 0)")
                term=f"p{side}_{c}_{h}"
                define(term,"Int",add(terms))
                new=f"m{side}_{c}_{h}"
                define(new,"Int",f"(ite (> {term} {best}) {term} {best})" if best!="0" else term)
                best=new
            define(f"s{side}_{c}","Int",best)
        for c in range(len(names)):
            wins=boolean("and",[f"({'>' if j<c else '>='} s{side}_{c} s{side}_{j})"
                                for j in range(len(names)) if j!=c])
            define(f"w{side}_{c}","Bool",wins)
    w=names.index(proof["diagnosis"])
    query("base",["(= cost 0)",f"wx_{w}"]+
          [f"(= sx_{c} {v})" for c,v in enumerate(proof["scores"])],"sat")
    query("safe",[f"(<= cost {proof['certified_through']})",f"(not wx_{w})"],"unsat")
    if proof["status"]=="flip":
        cut=[f"d{ids.index(t)}" for t in proof["deleted"]]
        query("witness",[f"(= cost {len(cut)})",*cut,f"wx_{names.index(proof['after'])}",f"(not wx_{w})"]+
              [f"(= sx_{c} {v})" for c,v in enumerate(proof["after_scores"])],"sat")
        if len(cut)==2 and len(case["pairs"])==1:
            query("unique",["(<= cost 2)",f"(not wx_{w})","(not "+boolean("and",cut)+")"],"unsat")
    differs=boolean("or",[f"(and wx_{c} (or (not wa_{c}) (and (> sx_{c} 0) (= sa_{c} 0))))"
                          for c in range(len(names))])
    query("restoration",["(<= cost 2)",differs],"unsat")
    if archive["minimum_bytes"]:
        # A smaller feasible archive must hit every obstruction. The
        # standalone checker verifies each obstruction's bad inference.
        edges=[e for d,e in archive["obstructions"]]
        eligible=[i for i in range(n) if any(e & (1<<i) for e in edges)]
        for i in eligible:
            text.append(f"(declare-const k{i} Bool)")
        price=add([f"(ite k{i} {sum(len(raw(v)) for v in obs[i].values())} 0)" for i in eligible])
        clauses=[boolean("or",[f"k{i}" for i in eligible if (1<<i)&e]) for e in edges]
        query("cheaper",[f"(< {price} {archive['bytes']})",*clauses],"unsat")
    return "\n".join(text)+"\n",expected


def run(binary,folder,split,maximum,start,step,timeout):
    solver=shutil.which(str(binary))
    if not solver or not 0<=start<step:
        raise ValueError("require z3 executable and valid shard")
    version=subprocess.check_output([solver,"--version"],text=True).strip()
    m=read(WEIGHTS)
    out=folder/"smt"
    out.mkdir(parents=True,exist_ok=True)
    counts=Counter()
    for j,(key,obs) in enumerate(stream(DATA,split)):
        if maximum and j>=maximum:
            break
        if j%step!=start:
            continue
        path=out/(key+".json")
        body,expect=encode(m,obs,read(folder/"checks"/(key+".json")))
        query=hashlib.sha256(body.encode()).hexdigest()
        if path.exists():
            previous=read(path)
            if (previous["sha256"]!=query or previous["solver"]!=version or
                    previous["verdicts"]!=dict(expect)):
                raise ValueError("stale SMT record")
        else:
            result=subprocess.run([solver,"-in","-smt2"],input=body,text=True,capture_output=True,timeout=timeout)
            if result.returncode or result.stdout.split()!=[x[1] for x in expect]:
                raise AssertionError((key,expect,result.stdout,result.stderr))
            tmp=path.with_suffix(".partial")
            write(tmp,dict(id=key,solver=version,sha256=query,verdicts=dict(expect)))
            tmp.replace(path)
        counts.update(dict(expect).values())
        if (j-start)%(step*12)==0:
            print(key,dict(counts),flush=True)
    print(version,dict(counts),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--z3",default="z3")
    ap.add_argument("--split",choices=("dev","test"),default="test")
    ap.add_argument("--out",type=Path,default=RUN)
    ap.add_argument("--start",type=int,default=0)
    ap.add_argument("--step",type=int,default=1)
    ap.add_argument("--max",type=int)
    ap.add_argument("--timeout",type=int,default=240)
    a=ap.parse_args()
    run(a.z3,a.out,a.split,a.max,a.start,a.step,a.timeout)
