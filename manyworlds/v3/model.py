"""Each trace has at most one positive ballot. A tie for owner emits no vote."""
from dataclasses import dataclass
from pathlib import Path

from ..model import digest, features, load_json, parse, require, uint
from ..v2.model import Model as V2, CHANNELS, channel


@dataclass(frozen=True)
class Model:
    services: tuple
    rank: int
    cuts: dict
    votes: tuple
    fingerprint: str

    @classmethod
    def read(cls,path):
        return cls.from_dict(load_json(Path(path).read_bytes()))

    @classmethod
    def from_dict(cls,m):
        require(m.get("format")=="manyworlds/3" and m.get("routing")=="unique-largest-or-zero",
                "expected a version 3 table")
        common=dict(m,format="manyworlds/2")
        del common["routing"]
        v=V2.from_dict(common)
        require(v.width==3 and v.rank>=2 and max(m["votes"])<=63,"outside version 3 limits")
        return cls(v.services,v.rank,v.cuts,tuple(m["votes"]),digest(m))

    def route(self,codes):
        vals=[self.votes[j] for j in codes]
        value=max(vals)
        if value==0 or vals.count(value)>1:
            return None
        service=vals.index(value)
        return service,channel(codes[service]),value

    def encode(self,observations):
        require(type(observations) is list,"expected a list of observations")
        ids,rows=[],[]
        for obs in observations:
            parsed=parse(obs)
            ids.append(parsed[0])
            rows.append(self.route(features(parsed,self.services,self.cuts)))
        require(len(ids)==len(set(ids)),"duplicate trace")
        return ids,rows

    def scores(self,rows):
        return scores(rows,len(self.services),self.rank)


def pools(rows,c):
    groups=[[[] for _ in CHANNELS] for _ in range(c)]
    for i,row in enumerate(rows):
        if row is not None:
            s,h,w=row
            require(uint(s,c-1) and uint(h,2) and uint(w,63) and w>0,"invalid vote")
            groups[s][h].append((w,i))
    for group in groups:
        for a in group:
            a.sort(key=lambda p:(-p[0],p[1]))
    return groups


def scores(rows,c,rank):
    return [max(sum(v for v,i in a[:rank]) for a in group) for group in pools(rows,c)]


def label(values):
    v=max(values)
    return values.index(v) if v else None
