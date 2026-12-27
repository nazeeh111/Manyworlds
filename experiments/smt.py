"""Emit independent, finite integer queries about the learned scores.

The SMT solver is external. The released checker has no solver dependency.
Here every positive survivor is gated by a count of stronger surviving votes.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import checker
from .io import read,stream,write
from .receipts import archived


def add(terms):
    if not terms:
        return "0"
    if len(terms)==1:
        return terms[0]
    return "(+ "+" ".join(terms)+")"


def encode(weights,obs,proof,unique=False):
    ids=checker.validate_observations(obs)
    rows=[checker.encode_one(weights,x) for x in obs]
    names=weights["services"]
    w=names.index(proof["diagnosis"])
    lines=["(set-logic QF_LIA)","(set-option :timeout 30000)"]
    for i in range(len(obs)):
        lines.append(f"(declare-const d{i} Bool)")
    lines.append("(define-fun cost () Int "+add([f"(ite d{i} 1 0)" for i in range(len(obs))])+")")
    for c in range(len(names)):
        ordered=sorted((i for i,v in enumerate(rows) if v[c]),key=lambda i:(-rows[i][c],i))
        terms=[]
        for j,i in enumerate(ordered):
            # Rank j survives into the pool iff enough of its predecessors
            # were deleted. Equal votes may be ordered by original position.
            keep=f"(not d{i})"
            if j>=weights["rank"]:
                count=add([f"(ite d{k} 1 0)" for k in ordered[:j]])
                keep=f"(and {keep} (>= {count} {1+j-weights['rank']}))"
            terms.append(f"(ite {keep} {rows[i][c]} 0)")
        lines.append(f"(define-fun s{c} () Int {add(terms)})")
    rivals=[f"({'>=' if c<w else '>'} s{c} s{w})" for c in range(len(names)) if c!=w]
    lines.append("(define-fun flips () Bool (or "+" ".join(rivals)+"))")
    expected=[]
    def query(condition,result):
        lines.extend(["(push 1)","(assert "+condition+")","(check-sat)","(pop 1)"])
        expected.append(result)
    base=" ".join(f"(= s{i} {v})" for i,v in enumerate(proof["scores"]))
    query("(and (= cost 0) (not flips) "+base+")","sat")
    query(f"(and (<= cost {proof['stable_through']}) flips)","unsat")
    if proof["status"]=="flip":
        terms=[f"d{ids.index(identity)}" for identity in proof["delete"]]
        scores=" ".join(f"(= s{c} {s})" for c,s in enumerate(proof["after_scores"]))
        query(f"(and (= cost {len(terms)}) flips {' '.join(terms)} {scores})","sat")
        if unique:
            query(f"(and (<= cost 2) flips (not (and {' '.join(terms)})))","unsat")
    return "\n".join(lines)+"\n",expected


def run(solver,folder,out,example,limit=None):
    model=read("weights/joint.json")
    checker.validate_weights(model)
    checks={q["id"]:q["proof"] for q in archived(folder,"checks")}
    binary=shutil.which(str(solver))
    if not binary:
        raise ValueError("missing z3 executable")
    version=subprocess.check_output([binary,"--version"],text=True).strip()
    print(version,flush=True)
    results={}
    counts=Counter()
    for i,(key,x) in enumerate(stream("data","test")):
        if limit and i>=limit:
            break
        p=checks[key]
        if p["input"]!=hashlib.sha256(checker.raw(x)).hexdigest() or p["budget"]!=2 or p["status"] not in ["flip","stable"]:
            raise ValueError("unexpected certificate")
        unique=key=="test-0017"
        smt,expected=encode(model,x,p,unique)
        if unique:
            example.parent.mkdir(exist_ok=True,parents=True)
            example.write_text(smt)
        proc=subprocess.run([binary,"-in","-smt2"],input=smt,text=True,stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,timeout=155,check=True)
        actual=proc.stdout.split()
        if expected!=actual:
            raise AssertionError((key,expected,actual,proc.stderr))
        results[key]={"sha256":hashlib.sha256(smt.encode()).hexdigest(),"results":actual}
        counts.update(actual)
        if i%32==0:
            print(key,dict(counts),flush=True)
    write(out,dict(solver=version,cases=len(results),counts=dict(counts),queries=results))
    print(len(results),dict(counts),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--z3",default="z3")
    ap.add_argument("--receipts",type=Path,default=Path("results"))
    ap.add_argument("--out",type=Path,default=Path("results/smt.json"))
    ap.add_argument("--example",type=Path,default=Path("examples/pair.smt2"))
    ap.add_argument("--max",type=int)
    ns=ap.parse_args()
    run(ns.z3,ns.receipts,ns.out,ns.example,ns.max)
