"""Build a single offline HTML file. Only validated fields from the released trials."""
import argparse
import base64
import gzip
import json
from math import nextafter
from pathlib import Path
from fractions import Fraction

from experiments.capture import ROUTES
from experiments.io import read,write,sha,labels,stream as standard
from manyworlds.model import features,parse,wire_size,digest,canonical,require,records
from manyworlds.v3 import Model
from round3.capture import ARMS,DATA,stream
from round3.calibrate import WEIGHTS
from round3.report import archived as first_log
from paired.trial import WEIGHTS as LATER,FOLDER
from paired.report import archived as second_log
from manyworlds.v3 import label

R1=Path("v3/results")
R2=Path("v3/paired/results")
ROSTER=sorted(ROUTES)


def records_for(model,obs):
    ans=[]
    for unit in obs:
        parsed=parse(unit)
        route=next(s["name"] for host,s in records(unit["traces"],"traces") if host=="gateway")
        codes=features(parsed,model.services,model.cuts)
        ans.append([parsed[0],wire_size(unit),ROSTER.index(route),*codes])
    return ans


def raw_inputs(which,cache):
    main=which=="first"
    model=Model.read(WEIGHTS if main else LATER)
    folder=DATA if main else FOLDER
    stamp=dict(inputs=sha(folder/"test.jsonl.gz"),model=model.fingerprint,parser=sha("manyworlds/model.py"))
    if cache and cache.exists():
        with gzip.open(cache,"rt") as f:
            obj=json.load(f)
        require(obj["stamp"]==stamp,"stale raw page cache")
        return obj["records"]
    items=((r["id"],r["arms"]["incident"]) for r in stream("test")) if main else standard(FOLDER,"test")
    result={}
    for key,obs in items:
        rows=records_for(model,obs)
        result[key]=dict(hash=digest(obs),rows=rows)
        if len(result)%120==0:
            print(which,len(result),flush=True)
    if cache:
        cache.parent.mkdir(exist_ok=True,parents=True)
        tmp=cache.with_suffix(".partial")
        with gzip.open(tmp,"wt",compresslevel=2) as f:
            json.dump(dict(stamp=stamp,records=result),f,separators=(",",":"))
        tmp.replace(cache)
    return result


def base_record(source,y,q):
    require(source["hash"]==q["proof"]["incident"] and sum(r[1] for r in source["rows"])==q["input_bytes"],
            "record binding")
    return dict(source,group=y["stratum"],truth=y["service"],kind=y["type"],affected=y["injected_indices"],
                checksum=digest(q["counts"]),index=q["index_hash"],indexBytes=q["index_bytes"],scores=q["scores"],
                targets=q["targets"],one=len(q["singles"]),two=len(q["pairs"]),depth=q["depth"])


def endpoints(model,r,rec):
    """For each attaining law, condition on the observed number of deletions."""
    c=rec["certificate"]
    require(c["source"]==r["hash"],"dependence input")
    if c["status"]!="complete":
        return None
    rows=[model.route(a[3:]) for a in r["rows"]]
    buckets=[[i for i,v in enumerate(rows) if (list(v) if v else None)==kind] for kind in c["types"]]
    require(list(map(len,buckets))==c["sizes"],"type mapping")
    out={}
    for key in ("lower","upper"):
        a=c[key]
        mass=[0]*49
        flips=[0]*49
        examples=[]
        for drops,w in a["atoms"]:
            gone=sorted(i for b,z in zip(buckets,drops,strict=True) for i in b[:z])
            k=len(gone)
            changed=label(model.scores([v for i,v in enumerate(rows) if i not in gone]))!=label(r["scores"])
            mass[k]+=w
            flips[k]+=w*changed
            if k==9:
                examples.append((w,gone,changed))
        require(Fraction(sum(flips),sum(mass))==Fraction(a["rate"]),"mixture rate")
        def displayed(v,u):
            if v==0 or v==u:
                return int(v==u)
            return min(nextafter(1.,0.),max(nextafter(0.,1.),v/u))
        size,gone,changed=max(examples)
        out[key]=dict(rate=displayed(sum(flips),sum(mass)),curve=[displayed(v,u) for v,u in zip(flips,mass)],
                      example=gone,changed=changed,exampleMass=str(size),
                      atNine=[str(flips[9]),str(mass[9])])
    return out


def profile(which,source):
    main=which=="first"
    y=labels(DATA if main else FOLDER,"test")
    model=Model.read(WEIGHTS if main else LATER)
    results=[]
    if main:
        for x,t in zip(first_log(R1,"extended"),first_log(R1,"interventions"),strict=True):
            key=x["id"]
            arms=x["arms"]
            q=arms["incident"]
            r=base_record(source[key],y[key],q)
            evidence=dict(repeat=arms["repeat"]["scores"],repair=arms["repair"]["scores"],deleted=t["removed_scores"],
                          secondary=y[key].get("secondary",{}).get("service"),errors=[t["outcomes"][a]["errors"] for a in ARMS],
                          bounded=q["frozen_check"]=="verified")
            results.append(dict(r,id=key[5:],arm=evidence))
    else:
        for a,g,z in zip(second_log(R2,"diagnosis"),second_log(R2,"outages"),second_log(R2,"dependence"),strict=True):
            key=a["id"]
            r=base_record(source[key],y[key],a["result"])
            r["causes"]={k:g[k] for k in ("counts","route","batch","paths","nodes")}
            r["risk"]=endpoints(model,r,z)
            results.append(dict(r,id=key[5:]))
    data=read((R1 if main else R2)/"summary.json")
    require(all(int(r["id"])==i for i,r in enumerate(results)),"identifier order")
    unique=next((x[5:] for x in data["unique_pairs"] if x not in data["unsupported_pairs"]),None)
    fail=next((x[5:] for x in data["stable_failures"]),None)
    if not unique:
        unique=next((r["id"] for r in results if r["depth"]==2 and r["truth"]),results[0]["id"])
    control=next((r["id"] for r in results if r["truth"] is None),None)
    report=dict(n=data["n"],totals=data["policies"],models=data["models"],gates=data["gates"],
                example=unique,failure=fail,control=control)
    if main:
        report.update(outcomes=data["intervention"],chosen="deployed")
        report["models"]["deployed"]={k:data[k] for k in ("correct","stable_wrong","stable_correct")}
    else:
        report.update(outages=data["groups"],chosen=data["selected"],risk=read(R2/"dependence.json")["incidents"],
                      compressed=read(R2/"compressed.json"),sparse=read(R2/"sparse.json"),
                      costs=read("v3/economy/results/summary.json")["all"])
    return dict(cases=results,report=report,votes=model.votes,rank=model.rank,fingerprint=model.fingerprint)


def build(out,cache):
    block={}
    for name in ("first","paired"):
        source=raw_inputs(name,cache/(name+".json.gz") if cache else None)
        block[name]=profile(name,source)
    model=Model.read(WEIGHTS)
    require(model.services==Model.read(LATER).services,"roster mismatch")
    block.update(services=model.services,routes=ROSTER)
    payload=canonical(block).decode().replace("<",r"\u003c")
    html=Path("lab/page.html").read_text()
    for token,body in [("/*FONT*/",base64.b64encode(Path("web/assets/PublicSans.ttf").read_bytes()).decode()),
                       ("/*COPYRIGHT*/",Path("web/assets/OFL.txt").read_text()),
                       ("/*STYLE*/",Path("lab/page.css").read_text()),
                       ("/*SIGNALS*/",payload),
                       ("/*LOGIC*/",Path("lab/engine.js").read_text()+"\n"+Path("lab/page.js").read_text())]:
        require(html.count(token)==1,token)
        html=html.replace(token,body)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(html)
    print(out,out.stat().st_size,sha(out))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("docs/v3.html"))
    p.add_argument("--cache",type=Path)
    p.add_argument("--prepare",action="store_true")
    a=p.parse_args()
    if a.prepare:
        if not a.cache:
            p.error("choose a private cache location")
        for name in ("first","paired"):
            raw_inputs(name,a.cache/(name+".json.gz"))
    else:
        build(a.out,a.cache)
