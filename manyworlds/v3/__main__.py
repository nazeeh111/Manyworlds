"""Local diagnosis, exact deletion counts and a binary fixed-model archive."""
import argparse
from fractions import Fraction
from hashlib import sha256
from importlib.resources import files
from itertools import combinations
import json
from pathlib import Path
import sys

from ..model import digest,load_json,require,wire_size
from ..otlp import assemble,requests,write_requests
from . import Model,audit,label,paths,spectrum
from .archive import Encoder,decode,importance
from .count import integrated,probability
from .collector import screen
from .compressed import budgeted,unpack
from . import sparse
from .dependence import bounds
from .gate import decisions,vector
from .outages import diagram,distribution,group_paths,probabilities
from .reverse import reverse_pivotal
from .wide import histogram


DEFAULT=Path("v3/paired/weights/deployed.json")
EXAMPLE=Path("v3/paired/example/incident.json")


def resource(path,default):
    if path is not None:
        return load_json(path.read_bytes())
    embedded=files("manyworlds.v3").joinpath("trained").joinpath(default.name)
    return load_json((embedded if embedded.is_file() else default).read_bytes())


def demo(m,model):
    import check_counts
    import check_v3
    obs=resource(None,EXAMPLE)
    enc=Encoder(model,obs)
    proof=audit(model,obs)
    answer=check_counts.verify(m,obs,proof,2)
    require(answer["counts"]==spectrum(model,enc.rows)["counts"],"independent count discrepancy")
    frame,meta=enc.build()
    receipt=check_counts.verify_archive(m,obs,frame,len(frame))
    ids=sorted(enc.ids.index(k)+1 for k in proof["deleted"])
    def fresh(drop):
        return check_v3.label(check_v3.evaluate(m,[check_v3.cast(m,o) for i,o in enumerate(obs,1) if i not in drop]))
    w=fresh([])
    positions=range(1,len(obs)+1)
    singles=[i for i in positions if fresh([i])!=w]
    pairs=[list(d) for d in combinations(positions,2) if fresh(d)!=w]
    restore=[i for i in positions if i not in ids and fresh([*ids,i])==w]
    require(not singles and pairs==[ids],"demonstration is not a unique pair")
    return dict(diagnosis=proof["diagnosis"],certified_through=proof["certified_through"],
                remove=ids,after=proof.get("after"),trace_count=len(obs),worlds=answer["worlds"],
                reversing_singles=singles,reversing_pairs=pairs,restored_by_one_more=restore,
                original_bytes=sum(map(wire_size,obs)),index_bytes=len(frame),
                basis_checks=receipt["basis"],all_counts_match=True,raw_retained=0)


def ordered_groups(spec,source):
    require(spec["incident"]==source,"wrong group input")
    groups=spec["groups"]
    require(type(groups) is dict,"group mapping required")
    order=spec.get("order",list(groups))
    require(type(order) is list and len(order)==len(groups) and set(order)==set(groups),"invalid group order")
    return {k:groups[k] for k in order}


def run(a):
    weights=resource(getattr(a,"weights",None),DEFAULT)
    model=Model.from_dict(weights)
    if a.action=="demo":
        return demo(weights,model)
    if a.expected and not a.archive:
        raise ValueError("a pinned digest applies only to --archive")
    if a.archive:
        require(a.action not in ("audit","retain","otlp"),"use the original observations for this operation")
        body=unpack(a.source.read_bytes(),a.expected)
        decoder=sparse.decode if body.startswith(sparse.MAGIC) else decode
        source,ids,rows,kept=decoder(model,body)
        if a.action=="export":
            require(kept,"no raw observations were retained")
            write_requests(list(kept.values()),a.out)
            return dict(exported=len(kept),positions=[i+1 for i in kept])
    else:
        require(a.action!="export","export requires --archive")
        if a.action in ("otlp","screen"):
            obs=assemble(requests(a.source),requests(a.logs) if a.logs else [])
        else:
            obs=load_json(sys.stdin.buffer.read() if str(a.source)=="-" else a.source.read_bytes())
        if a.action=="screen":
            frame,info=screen(model,obs,requests(a.selected) if a.selected else None)
            with a.out.open("xb") as f:
                f.write(frame)
            return info
        if a.action=="audit":
            return audit(model,obs,a.budget)
        if a.action=="verify":
            import check_counts
            checked=check_counts.verify(weights,obs,load_json(a.proof.read_bytes()),a.budget,a.limit)
            counts=checked.pop("counts")
            if a.counts:
                proof=load_json(a.counts.read_bytes())
                require(proof.get("status")=="complete" and digest(proof.get("counts"))==digest(counts)
                        and proof.get("model")==model.fingerprint and proof.get("source")==digest(obs)
                        and proof.get("services")==[*model.services,None] and proof.get("size")==len(obs),
                        "distribution or source mismatch")
                checked["distribution"]=True
            if a.frame:
                raw=a.frame.read_bytes()
                require(len(raw)<=a.bytes,"stored archive exceeds byte cap")
                body=unpack(raw)
                if body.startswith(sparse.MAGIC):
                    import check_sparse
                    receipt=check_sparse.verify(weights,obs,raw,a.bytes)
                else:
                    receipt=check_counts.verify_archive(weights,obs,body,len(body))
                receipt.update(stored_bytes=len(raw),stored_sha256=sha256(raw).hexdigest())
                checked["archive"]=receipt
            return checked
        if a.action in ("retain","otlp"):
            enc=Encoder(model,obs)
            if a.sparse:
                frame,info=sparse.build(enc,a.bytes,a.utility,a.limit)
            elif a.gzip:
                frame,info=budgeted(enc,a.bytes,a.utility,a.limit)
            else:
                if a.bytes is not None and a.utility=="pivotal" and a.bytes>enc.minimum:
                    require(len(obs)<=256,"use --utility score or a votes-only archive above 256 traces")
                    enc._values=importance(reverse_pivotal(model,enc.rows))
                frame,info=enc.build(a.bytes,a.limit,a.utility)
            info["input_bytes"]=sum(map(wire_size,obs))
            if frame is not None:
                info["positions"]=[i+1 for i in info.pop("kept")]
                with a.out.open("xb") as f:
                    f.write(frame)
            return info
        ids,rows=model.encode(obs)
        source=digest(obs)
    if a.action=="predict":
        drop={i-1 for i in a.drop}
        require(len(drop)==len(a.drop) and all(0<=i<len(rows) for i in drop),"invalid or repeated trace number")
        scores=model.scores([r for i,r in enumerate(rows) if i not in drop])
        w=label(scores)
        return dict(diagnosis=model.services[w] if w is not None else None,
                    supported=w is not None,scores=dict(zip(model.services,scores)),
                    traces=len(rows)-len(drop),removed=sorted(a.drop),model=model.fingerprint,source=source)
    if a.action=="targets":
        base,ways=paths(model,rows)
        return dict(scores=base,source=source,targets=[
            dict(service=name,minimum=len(ways[i]) if i in ways else None,
                 positions=[j+1 for j in ways[i]] if i in ways else None)
            for i,name in [*enumerate(model.services),(None,None)]])
    if a.action=="bounds":
        return bounds(model,rows,source,a.loss,a.limit)
    if a.action=="outages":
        spec=load_json(a.groups.read_bytes())
        graph=diagram(model,rows,ordered_groups(spec,source),a.limit)
        if graph["status"]!="complete":
            return graph
        p=probabilities(graph,{k:a.loss for k in graph["groups"]})
        return dict(status="complete",services=[*model.services,None],counts=distribution(graph),
                    paths=group_paths(graph),work=graph["work"],nodes=len(graph["nodes"]),
                    probabilities=list(map(str,p)),source=source)
    if len(rows)>(256 if a.action=="influence" else 1024):
        return dict(status="unresolved",reason="portable query size limit")
    if a.action=="influence":
        vals=reverse_pivotal(model,rows)
        return dict(source=source,rows=[dict(position=i+1,trace=tid,pivotal_counts=q,average=str(integrated(q)))
                                   for i,(tid,q) in enumerate(zip(ids,vals))])
    if len(rows)>96:
        law=dict(status="complete",size=len(rows),counts=histogram(model,rows),work={"method":"grouped"})
    else:
        law=spectrum(model,rows)
    if a.action=="triage":
        gate=resource(a.gate,DEFAULT.with_name("gate.json"))
        base=model.scores(rows)
        x=vector(rows,base,law["counts"])
        w=label(base)
        return dict(diagnosis=model.services[w] if w is not None else None,
                    report=decisions(model,gate,x),source=source,scope="empirical, original window only")
    return dict(law,services=[*model.services,None],source=source,model=model.fingerprint,
                worlds=1<<len(rows),loss=str(a.loss),
                probabilities=[str(probability(q,a.loss)) for q in law["counts"]])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("demo",help="run the packaged example and both checks").set_defaults(out=None)
    for name in ("predict","audit","verify","spectrum","targets","influence","triage","retain","otlp","export","outages","bounds","screen"):
        q=sub.add_parser(name)
        q.add_argument("source",type=Path)
        q.add_argument("--weights",type=Path,help="override the deployed paired model")
        q.add_argument("--out",type=Path,required=name in ("retain","otlp","export","screen"),help="new output path")
        if name not in ("retain","otlp","audit","verify","screen"):
            q.add_argument("--archive",action="store_true",help="input is a binary vote archive")
            q.add_argument("--expected",help="trusted SHA-256 of the input archive")
        else:
            q.set_defaults(archive=False,expected=None)
        if name=="predict":
            q.add_argument("--drop",type=int,nargs="+",default=[],help="one-based trace numbers")
        if name in ("audit","verify"):
            q.add_argument("--budget",type=int,required=True)
        if name=="verify":
            q.add_argument("--proof",type=Path,required=True)
            q.add_argument("--counts",type=Path)
            q.add_argument("--frame",type=Path)
            q.add_argument("--bytes",type=int)
            q.add_argument("--limit",type=int,default=1<<22)
        if name in ("retain","otlp"):
            q.add_argument("--bytes",type=int,help="maximum file size, default votes and trace IDs only")
            form=q.add_mutually_exclusive_group()
            form.add_argument("--gzip",action="store_true",help="greedily fit the compressed file under this exact cap")
            form.add_argument("--sparse",action="store_true",help="gzip, without IDs for omitted zero votes. Address by position")
            q.add_argument("--utility",choices=("score","pivotal","count"),default="pivotal")
            q.add_argument("--limit",type=int,default=500000)
        if name=="otlp":
            q.add_argument("--logs",type=Path)
        if name=="screen":
            q.add_argument("--logs",type=Path,required=True)
            q.add_argument("--selected",type=Path,help="check the Collector span decisions against this file")
        if name=="triage":
            q.add_argument("--gate",type=Path)
        if name in ("spectrum","outages","bounds"):
            q.add_argument("--loss",type=Fraction,default=Fraction(19,100))
        if name=="bounds":
            q.add_argument("--limit",type=int,default=4000,help="pivot limit per endpoint")
        if name=="outages":
            q.add_argument("--groups",type=Path,required=True)
            q.add_argument("--limit",type=int,default=250000)
    a=p.parse_args()
    if a.action=="verify" and (a.frame is None)!=(a.bytes is None):
        p.error("--frame and --bytes must be supplied together")
    try:
        if a.out and a.out.exists():
            raise FileExistsError(a.out)
        result=run(a)
        payload=json.dumps(result,indent=2,allow_nan=False)+"\n"
        if a.out and a.action not in ("retain","otlp","export","screen"):
            with a.out.open("x") as f:
                f.write(payload)
        else:
            sys.stdout.write(payload)
        if result.get("status")=="unresolved" and a.action in ("retain","otlp"):
            raise SystemExit(2)
    except (ValueError,TypeError,KeyError,AttributeError,OSError,IndexError,OverflowError,ZeroDivisionError) as e:
        p.exit(2,f"cannot process input: {e}\n")


if __name__=="__main__":
    main()
