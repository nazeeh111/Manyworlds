"""Trace-local encoder with mutually exclusive evidence channels."""
from dataclasses import dataclass
from pathlib import Path

from ..model import SIZE, digest, features, load_json, parse, require, scores, uint

CHANNELS = ("latency", "warning", "failure")


def channel(index):
    # The low 24 states are status × log level × peer alarm × gateway error.
    low = (index - 1) % 24 if index else 0
    return 2 if low >= 8 else int(low >= 4)


def collapse(values, width):
    return tuple(max(values[i:i+width]) for i in range(0,len(values),width))


@dataclass(frozen=True)
class Model:
    services: tuple
    rank: int
    width: int
    cuts: dict
    table: tuple
    fingerprint: str

    @classmethod
    def read(cls, path):
        return cls.from_dict(load_json(Path(path).read_bytes()))

    @classmethod
    def from_dict(cls, spec):
        require(set(spec)=={"format","services","rank","channels","cuts_ns","votes","training"}
                and spec["format"]=="manyworlds/2", "unsupported weights")
        names, cuts, rank = spec["services"], spec["cuts_ns"], spec["rank"]
        require(type(names) is list and 2<=len(names)<=64 and
                all(type(s) is str and s and s!="gateway" for s in names) and
                names==sorted(set(names)), "invalid class order")
        require(type(cuts) is dict and set(cuts)==set(names), "reference coverage")
        for edges in cuts.values():
            require(type(edges) is list and len(edges)==23 and all(uint(t,2**64-1) for t in edges)
                    and sorted(set(edges))==edges, "invalid duration bins")
        require(uint(rank,64) and rank>0, "invalid rank")
        require(spec["channels"] in (list(CHANNELS),["any"]), "unknown channel rule")
        width=len(spec["channels"])
        table=spec["votes"]
        require(type(table) is list and len(table)==SIZE and table[0]==0 and
                all(uint(x,4095) for x in table), "invalid table")
        encoded=tuple(tuple(x if j==channel(i)%width else 0 for j in range(width))
                      for i,x in enumerate(table))
        return cls(tuple(names),rank,width,{k:tuple(v) for k,v in cuts.items()},encoded,digest(spec))

    def encode(self, obs):
        require(type(obs) is list, "expected an observation list")
        ids, rows = [], []
        for observation in obs:
            parsed=parse(observation)
            ids.append(parsed[0])
            codes=features(parsed,self.services,self.cuts)
            rows.append(tuple(x for code in codes for x in self.table[code]))
        require(len(ids)==len(set(ids)), "duplicate trace ID")
        return ids, rows

    def scores(self, rows):
        return collapse(scores(rows,self.rank,self.width*len(self.services)),self.width)
