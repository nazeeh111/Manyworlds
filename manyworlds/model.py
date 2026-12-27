"""Portable model. Every decision after export uses only integer operations."""
from bisect import bisect_right
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re


class Invalid(ValueError):
    """Outside the supported OTLP profile or weight format."""


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(x):
    return sha256(canonical(x)).hexdigest()


def load_json(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise Invalid("duplicate JSON key")
        return obj
    def reject(token):
        raise Invalid("invalid JSON constant "+token)
    return json.loads(text, object_pairs_hook=unique, parse_constant=reject)


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def uint(x, limit):
    return type(x) is int and 0 <= x <= limit


def identity(s, length):
    return isinstance(s, str) and len(s) == length and bool(re.fullmatch("[0-9a-f]+",s)) and int(s,16) > 0


def records(payload, signal):
    traces = signal == "traces"
    kind = "Spans" if traces else "Logs"
    key = "spans" if traces else "logRecords"
    for group in payload["resource"+kind]:
        names = [x["value"]["stringValue"] for x in group["resource"]["attributes"] if x["key"]=="service.name"]
        require(len(names)==1 and isinstance(names[0],str) and names[0], "need one service.name per resource")
        for scope in group["scope"+kind]:
            for row in scope[key]:
                yield names[0], row


def parse(obs):
    """One unit is one trace plus its logs. Support multiple spans per service."""
    require(isinstance(obs,dict) and set(obs)=={"traces","logs"}, "expected trace and log requests")
    ids, parents, spans, logs = {}, set(), [], []
    tid = None
    for name, span in records(obs["traces"], "traces"):
        sid = span["spanId"]
        tid = tid or span["traceId"]
        require(identity(tid,32) and span["traceId"]==tid, "mixed or invalid trace ID")
        require(identity(sid,16) and sid not in ids, "invalid or repeated span ID")
        if span.get("parentSpanId"):
            parent = span["parentSpanId"]
            require(identity(parent,16) and parent!=sid, "invalid parent")
            parents.add(parent)
        a, b = span["startTimeUnixNano"], span["endTimeUnixNano"]
        require(all(type(t) is str and re.fullmatch(r"[0-9]{1,20}",t) for t in (a,b)), "timestamps must be decimal strings")
        require(0 < int(a) <= int(b) < 1<<64, "invalid span interval")
        code = span.get("status",{}).get("code",0)
        require(uint(code,2), "invalid span status")
        ids[sid] = name
        spans.append((name,int(b)-int(a),code==2))
    require(tid and parents <= ids.keys(), "empty trace or missing parent")
    for name, record in records(obs["logs"],"logs"):
        require(record["traceId"]==tid and ids.get(record["spanId"])==name, "unlinked log")
        severity = record.get("severityNumber",0)
        require(uint(severity,24), "invalid severity")
        logs.append((name,severity))
    return tid, spans, logs


def index(lat, peer, error, level, trouble, failed):
    """The exported network is a table over its complete finite input space."""
    return 1 + (((((lat*8+peer)*2+error)*3+level)*2+trouble)*2+failed)


SIZE = 1+24*8*2*3*2*2


def features(parsed, services, cuts):
    _, spans, logs = parsed
    times, errors, levels = {}, set(), {}
    for s, duration, error in spans:
        times[s] = max(times.get(s,0),duration)
        if error:
            errors.add(s)
    for s, severity in logs:
        levels[s] = max(levels.get(s,0), int(severity>=13)+int(severity>=17))
    bins = {s:bisect_right(cuts[s],times[s]) for s in services if s in times}
    row = []
    for s in services:
        if s not in bins:
            row.append(0)
            continue
        peer = max((v for t,v in bins.items() if t!=s), default=0)//3
        trouble = int(any(t!=s and (t in errors or levels.get(t,0)) for t in bins))
        row.append(index(bins[s],peer,int(s in errors),levels.get(s,0),trouble,int("gateway" in errors)))
    return row


@dataclass(frozen=True)
class Model:
    services: tuple
    rank: int
    cuts: dict
    votes: tuple
    fingerprint: str

    @classmethod
    def read(cls,path):
        m = load_json(Path(path).read_bytes())
        require(set(m)=={"format","services","rank","cuts_ns","votes","training"} and m["format"]=="manyworlds/1", "unsupported weights")
        names = m["services"]
        require(isinstance(names,list) and 2<=len(names)<=64 and all(type(s) is str and s and s!="gateway" for s in names)
                and names==sorted(set(names)), "invalid service order")
        require(uint(m["rank"],64) and m["rank"]>0, "invalid rank")
        cuts = m["cuts_ns"]
        require(set(cuts)==set(names), "missing reference")
        for v in cuts.values():
            require(len(v)==23 and all(uint(t,2**64-1) for t in v) and v==sorted(set(v)), "invalid duration bins")
        table = m["votes"]
        require(len(table)==SIZE and table[0]==0 and all(uint(x,4095) for x in table), "invalid vote table")
        return cls(tuple(names),m["rank"],{s:tuple(cuts[s]) for s in names},tuple(table),digest(m))

    def encode(self, observations):
        ids, rows = [], []
        require(type(observations) is list, "expected a list of observations")
        for obs in observations:
            x = parse(obs)
            ids.append(x[0])
            rows.append(tuple(self.votes[i] for i in features(x,self.services,self.cuts)))
        require(len(ids)==len(set(ids)), "a trace ID must occur once")
        return ids,rows


def wire_size(obs):
    """OTLP/HTTP JSON request bodies, excluding transport headers and framing."""
    return len(canonical(obs["traces"])) + len(canonical(obs["logs"]))


def scores(votes, rank, classes):
    return tuple(sum(sorted((row[c] for row in votes),reverse=True)[:rank]) for c in range(classes))


def winner(values):
    # Services have a fixed public order. A tie goes to the lower index.
    return max(range(len(values)),key=values.__getitem__)
