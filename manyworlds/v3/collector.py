"""Compile a sufficient raw-trace filter from all possible normal feature cells.

A pure span decision cannot see a warning present only in a linked log. Hold
the complete source until the log union and the span selection are both final.
"""
import re
from hashlib import sha256

from ..model import index,parse,require,records
from .archive import Encoder


def rule(model):
    """Find the largest prefix of bins in which ordinary traces never vote."""
    for threshold in range(24):
        if any(model.votes[index(i,h,0,0,0,0)] for i in range(threshold+1)
               for h in range(threshold//3+1)):
            break
    else:
        # Staying conservative also keeps durations in the last bin.
        threshold=23
    cuts={s:(model.cuts[s][threshold-1] if threshold else 0) for s in model.services}
    require(all(t<2**63 for t in cuts.values()),"Collector duration limit")
    return dict(model=model.fingerprint,latency_ns=cuts,threshold_bin=threshold,
                retain_errors=True,restore_worker_log_at=13,
                zero_cells=threshold*((threshold-1)//3+1))


def condition(policy):
    lines=[]
    for name,cut in sorted(policy["latency_ns"].items()):
        require(re.fullmatch("[a-zA-Z0-9_.-]+",name),"service name outside the OTTL template profile")
        lines.append('            - \'resource.attributes["service.name"] == "'+name+
                     '" and (span.end_time_unix_nano - span.start_time_unix_nano) >= '+str(cut)+"'")
    return "\n".join(lines)


def selection(policy,obs):
    tid,spans,logs=parse(obs)
    cuts=policy["latency_ns"]
    reserve=any(err or (s in cuts and t>=cuts[s]) for s,t,err in spans)
    signal=any(s in cuts and level>=policy["restore_worker_log_at"] for s,level in logs)
    return reserve,signal


def screen(model,obs,selected=None):
    x=Encoder(model,obs)
    policy=rule(model)
    rows=[selection(policy,o) for o in obs]
    candidates=[j for j,(span,log) in enumerate(rows) if span]
    keep=[j for j,(span,log) in enumerate(rows) if span or log]
    if selected is not None:
        # The complete original spool supplies the final bodies. Only trace
        # membership is consumed from the tail sampler.
        actual={r["traceId"] for batch in selected for s,r in records(batch,"traces")}
        require(actual=={x.ids[j] for j in candidates},"incomplete or foreign Collector output. Keep the full spool")
    require(all(r is None or j in keep for j,r in enumerate(x.rows)),"filter missed a positive vote")
    frame=x.serialize(keep)
    return frame,dict(status="complete",policy=policy,bytes=len(frame),digest=sha256(frame).hexdigest(),
                      selected_checked=selected is not None,observations=len(obs),
                      span_candidates=len(candidates),restored_by_logs=len(keep)-len(candidates),
                      positions=[i+1 for i in keep],raw_bytes=sum(len(x.raw[i])-9 for i in keep))
