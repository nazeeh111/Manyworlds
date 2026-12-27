"""A self-contained browser replay of all 768 held-out cases."""
import argparse
from base64 import b64encode
import gzip
import json
from pathlib import Path

from experiments.io import labels, read, sha, stream
from manyworlds.model import parse, records, wire_size
from .challenge import DATA, WEIGHTS
from .records import DEST, archived


def corpus():
    model=read(WEIGHTS)
    names=model["services"]
    y=labels(DATA,"test")
    result=[]
    for ((key,obs),q) in zip(stream(DATA,"test"),archived(DEST,"checks"),strict=True):
        if q["id"]!=key:
            raise ValueError("receipt order")
        rows=[]
        for x in obs:
            tid,spans,logs=parse(x)
            elapsed={s:t for s,t,_ in spans}
            if len(elapsed)!=len(spans):
                raise ValueError("browser profile requires one span per observed worker")
            flags=sum(1<<i for i,s in enumerate(names+["gateway"]) if any(k==s and e for k,_,e in spans))
            levels=[max((v for k,v in logs if k==s),default=0) for s in names]
            op=next(z["name"] for s,z in records(x["traces"],"traces") if s=="gateway")
            rows.append([tid,op,elapsed["gateway"],wire_size(x),len(logs),flags,levels,
                         [elapsed.get(s,-1) for s in names]])
        result.append(dict(key=key,truth=y[key]["service"],mode=y[key]["type"],group=y[key]["stratum"],
                           injected=y[key]["injected_indices"],records=rows,proof=q["proof"],receipt=q["receipt"],
                           check=q["full_sha256"],single=len(q["singles"]),pairs=len(q["pairs"])))
        if len(result)%96==0:
            print(len(result),"windows compiled",flush=True)
    return {"model":model,"cases":result,"example":read("v2/examples/case.json")["id"]}


def build_cache(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    stamp={f:sha(f) for f in [str(WEIGHTS),str(DATA/"test.jsonl.gz"),str(DATA/"test.labels.json"),
                               str(DEST/"checks.jsonl.gz"),"v2/examples/case.json"]}
    if path.exists():
        with gzip.open(path,"rt") as f:
            bundle=json.load(f)
        if bundle["stamp"]!=stamp:
            raise ValueError("stale site cache")
        return bundle["data"]
    obj=corpus()
    part=path.with_suffix(".partial")
    with gzip.open(part,"wt",compresslevel=1) as f:
        json.dump(dict(stamp=stamp,data=obj),f,separators=(",",":"))
    part.replace(path)
    return obj


def compact(group):
    fields=("correct","stable_correct","stable_wrong","percent","bytes","identical_windows","changed_worlds")
    return dict(n=group["n"],bytes=group["input_bytes"],
                methods={k:dict({f:x[f] for f in fields},cost=x["us"]["bounded_branch"]["p50"],
                                select=x["us"]["select"]["p50"]) for k,x in group["methods"].items()},
                models={k:{f:x[f] for f in ("correct","stable_correct","stable_wrong","searches")}
                        for k,x in group["models"].items()})


def render(data,path):
    report=read(DEST/"summary.json")
    data["results"]=dict(all=compact(report),**{k:compact(v) for k,v in report["by_stratum"].items()})
    data["stats"]=read(DEST/"challenge.json")
    # A single digit identifies the correctness × stability outcome. The
    # public per-window records remain the source of every displayed count.
    outcomes={key:[] for key in report["methods"]}
    selections={key:[] for key in outcomes}
    for entry,result in zip(data["cases"],archived(DEST,"trials"),strict=True):
        if result["id"]!=entry["key"]:
            raise ValueError("wrong trial order")
        for key,r in result["methods"].items():
            outcomes[key].append("3" if r["stable_wrong"] else "2" if not r["correct"] else
                                 "1" if r["stable_correct"] else "0")
            # Exactly 48 observations, bit i corresponds to original trace i.
            keep=r["keep"]
            if keep!=sorted(set(keep)) or any(i<0 or i>=48 for i in keep):
                raise ValueError("invalid trial selection")
            selections[key].append(f"{sum(1<<i for i in keep):012x}")
    data["outcomes"]={k:"".join(a) for k,a in outcomes.items()}
    data["selections"]={k:"".join(a) for k,a in selections.items()}
    payload=json.dumps(data,separators=(",",":"),ensure_ascii=False).replace("<",r"\u003c")
    page=Path("web/lab.html").read_text()
    for marker,content in [
        ("/*FONT*/",b64encode(Path("web/assets/PublicSans.ttf").read_bytes()).decode()),
        ("/*NOTICE*/",Path("web/assets/OFL.txt").read_text()),
        ("/*STYLE*/",Path("web/lab.css").read_text()),
        ("/*SCRIPT*/",Path("web/engine.js").read_text()+"\n"+Path("web/lab.js").read_text()),
        ("/*DATA*/",payload)]:
        if page.count(marker)!=1:
            raise ValueError("missing template marker "+marker)
        page=page.replace(marker,content)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(page)
    print(path,sha(path),path.stat().st_size)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--cache",type=Path)
    ap.add_argument("--prepare",action="store_true")
    ap.add_argument("--out",type=Path,default=Path("docs/index.html"))
    a=ap.parse_args()
    if a.prepare and not a.cache:
        ap.error("--prepare requires a cache path")
    compiled=build_cache(a.cache) if a.cache else corpus()
    if not a.prepare:
        render(compiled,a.out)
