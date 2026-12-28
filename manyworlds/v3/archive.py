"""A bounded archive for the fixed model. Decoding recovers every trace ID.

A positive record stores two vote bytes and the ID. Selected raw observations
replace that record. The trailing digest detects damage, not a dishonest writer.
"""
from hashlib import sha256
from math import factorial
from struct import pack, unpack

from ..model import Invalid,canonical,digest,identity,load_json,require,uint
from .count import pivotal

MAGIC=b"MW3C\x01"
OVERHEAD=len(MAGIC)+32+32+4+32


def _record(tid,row):
    if row is None:
        return b"\0"+bytes.fromhex(tid)
    s,h,w=row
    require(uint(s,63) and uint(h,2) and uint(w,63) and w>0,"invalid ballot")
    return b"\1"+bytes.fromhex(tid)+pack(">H",(s<<8)|(h<<6)|w)


def _body(obs):
    spans,logs=(canonical(obs[k]) for k in ("traces","logs"))
    return b"\2"+pack(">II",len(spans),len(logs))+spans+logs


def importance(rows):
    """Integer numerator of the average probability of changing the decision."""
    n=len(rows)
    scale=[factorial(k)*factorial(n-1-k) for k in range(n)]
    return [sum(v*w for v,w in zip(q,scale,strict=True)) for q in rows]


def choose(costs,values,budget,limit=500000):
    """Maximize total selected utility, then count, then minimize cost.

    The frontier is exact up to a stated work bound. The empty selection is
    always feasible. If work runs out the caller can still keep all votes.
    """
    require(len(costs)==len(values) and uint(budget,2**63-1) and uint(limit,2**63-1),"budget or limit")
    frontier={0:(0,0,0)}
    work=0
    for j,(cost,value) in enumerate(zip(costs,values)):
        require(type(cost) is int and cost>0 and type(value) is int and value>=0,"invalid utility")
        if work+len(frontier)>limit:
            return [],False,work
        work+=len(frontier)
        nxt=frontier.copy()
        for spent,(score,n,mask) in frontier.items():
            new=spent+cost
            if new<=budget:
                item=score+value,n+1,mask|(1<<j)
                if new not in nxt or nxt[new][:2]<item[:2]:
                    nxt[new]=item
        frontier={}
        best=(-1,-1)
        for price in sorted(nxt):
            if nxt[price][:2]>best:
                frontier[price]=nxt[price]
                best=nxt[price][:2]
    chosen=frontier[max(frontier)][2]
    return [j for j in range(len(costs)) if (chosen>>j)&1],True,work


class Encoder:
    """Compute shared inputs once when exploring multiple byte limits."""

    def __init__(self,model,obs):
        self.model=model
        self.ids,self.rows=model.encode(obs)
        self.head=MAGIC+bytes.fromhex(model.fingerprint)+bytes.fromhex(digest(obs))+pack(">I",len(obs))
        self.compact=[_record(i,v) for i,v in zip(self.ids,self.rows)]
        self.raw=[_body(o) for o in obs]
        self.minimum=OVERHEAD+sum(map(len,self.compact))
        self.costs=[len(a)-len(b) for a,b in zip(self.raw,self.compact)]
        self._values=None

    def serialize(self,keep):
        chosen=set(keep)
        require(len(chosen)==len(keep) and all(uint(i,len(self.ids)-1) for i in keep),"bad keep list")
        frame=self.head+b"".join(a if i in chosen else self.compact[i] for i,a in enumerate(self.raw))
        return frame+sha256(frame).digest()

    def build(self,cap=None,limit=500000,utility="pivotal"):
        require(utility in ("pivotal","score","count"),"unknown utility")
        if cap is None:
            cap=self.minimum
        require(uint(cap,2**63-1) and uint(limit,2**63-1),"cap or work limit")
        if cap<self.minimum:
            return None,dict(status="unresolved",reason="insufficient bytes for the vote records",
                             required=self.minimum,cap=cap)
        if cap==self.minimum:
            keep,optimal,work=[],True,0
        else:
            if utility=="pivotal":
                if self._values is None:
                    self._values=importance(pivotal(self.model,self.rows))
                values=self._values
            elif utility=="score":
                values=[v[2] if v else 0 for v in self.rows]
            else:
                values=[1]*len(self.rows)
            keep,optimal,work=choose(self.costs,values,cap-self.minimum,limit)
        frame=self.serialize(keep)
        require(len(frame)<=cap,"cap exceeded")
        return frame,dict(status="complete",cap=cap,bytes=len(frame),raw_bytes=sum(len(self.raw[i])-9 for i in keep),
                          kept=keep,utility=utility,utility_optimal=optimal,selection_states=work,
                          digest=sha256(frame).hexdigest(),records=len(self.ids))


def decode(model,frame,expected=None):
    """To load after ingest, bind to a digest that the caller retained separately."""
    require(isinstance(frame,bytes) and len(frame)>=OVERHEAD and frame.startswith(MAGIC),"bad header")
    if expected is not None:
        require(sha256(frame).hexdigest()==expected,"archive digest mismatch")
    require(sha256(frame[:-32]).digest()==frame[-32:],"damaged archive")
    pos=len(MAGIC)
    def take(n):
        nonlocal pos
        require(pos+n<=len(frame)-32,"truncated record")
        pos+=n
        return frame[pos-n:pos]
    require(take(32).hex()==model.fingerprint,"wrong model")
    source=take(32).hex()
    n=unpack(">I",take(4))[0]
    ids,rows,stored=[],[],{}
    for i in range(n):
        tag=take(1)[0]
        if tag==2:
            a,b=unpack(">II",take(8))
            obs=dict(traces=load_json(take(a)),logs=load_json(take(b)))
            names,values=model.encode([obs])
            tid,row=names[0],values[0]
            stored[i]=obs
        else:
            require(tag in (0,1),"record kind")
            tid=take(16).hex()
            require(identity(tid,32),"bad trace ID")
            row=None
            if tag==1:
                value=unpack(">H",take(2))[0]
                s,h,w=value>>8,(value>>6)&3,value&63
                require(s<len(model.services) and h<=2 and w>0,"invalid vote")
                row=(s,h,w)
        ids.append(tid)
        rows.append(row)
    require(len(set(ids))==n and pos==len(frame)-32,"duplicate or trailing record")
    return source,ids,rows,stored
