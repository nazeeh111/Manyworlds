"""Compile a self-contained static browser demo from the verified held-out cases."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import gzip

from manyworlds.model import Model,parse,wire_size,records
from manyworlds.retention import preserve
from .io import labels,stream,read


def load_receipts(folder):
    if folder.is_file():
        with gzip.open(folder) as f:
            return {o["id"]:o for o in map(json.loads,f)}
    return {p.stem:read(p) for p in folder.glob("test-*.json")}


def payload(receipts,limit):
    truth=labels("data","test")
    model=Model.read("weights/joint.json")
    names=model.services
    cases=[]
    checks=load_receipts(receipts)
    for i,(key,obs) in enumerate(stream("data","test")):
        if i==limit:
            break
        case=checks[key]
        y=truth[key]
        _,rows=model.encode(obs)
        indices,active,_=preserve(rows,model.rank,len(names),2)
        records_out=[]
        for j,o in enumerate(obs):
            tid,spans,logs=parse(o)
            elapsed={s:ns for s,ns,e in spans}
            status=sum(1<<k for k,s in enumerate((*names,"gateway")) if any(t==s and e for t,ns,e in spans))
            levels=[max([v for t,v in logs if t==s]+[0]) for s in names]
            op=next(r["name"] for s,r in records(o["traces"],"traces") if s=="gateway")
            records_out.append([tid,op,elapsed["gateway"],wire_size(o),len(logs),status,levels,
                                [elapsed.get(s,-1) for s in names]])
        cases.append(dict(key=key,truth=y["service"],mode=y["type"],shift=y["shift"],
                          injected=y["injected_indices"],keep=indices,records=records_out,
                          check=case["fresh_matrix_sha256"],proof=case["proof"]))
    if len(cases)!=limit:
        raise ValueError("case count")
    return {"model":read("weights/joint.json"),"cases":cases}


def render(data,out):
    text=Path("web/replay.html").read_text().replace("/*SCRIPT*/",Path("web/scoring.js").read_text()+Path("web/replay.js").read_text())
    font=b64encode(Path("web/assets/PublicSans.ttf").read_bytes()).decode()
    notice=Path("web/assets/OFL.txt").read_text()
    stats=read("results/summary.json")
    fields=("bytes","correct","stable_correct","stable_wrong","changed_worlds","traces")
    def table(group):
        return {"n":group["n"],"bytes":group["bytes"],
                "methods":{k:dict({f:v[f] for f in fields},cost=v["verification"]["us"]["groups_bound"]["p50"])
                           for k,v in group["policies"].items()}}
    data["comparisons"]={"all":table(stats),**{k:table(v) for k,v in stats["by_traffic"].items()}}
    encoded=json.dumps(data,separators=(",",":")).replace("<",r"\u003c")
    out.write_text(text.replace("/*FONT*/",font).replace("/*LICENSE*/",notice).replace("/*PAYLOAD*/",encoded))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--receipts",type=Path,default=Path("results/checks.jsonl.gz"))
    p.add_argument("--out",type=Path,default=Path("docs/index.html"))
    p.add_argument("--cache",type=Path,help="optional private build cache for iterative UI work")
    p.add_argument("--limit",type=int,default=384)
    ns=p.parse_args()
    if ns.cache and ns.cache.exists():
        data=read(ns.cache)
        if len(data["cases"])!=ns.limit:
            raise ValueError("stale cache")
    else:
        data=payload(ns.receipts,ns.limit)
        if ns.cache:
            ns.cache.write_text(json.dumps(data,separators=(",",":")))
    render(data,ns.out)
    print(len(data["cases"]),"incidents",ns.out,ns.out.stat().st_size,"bytes")
