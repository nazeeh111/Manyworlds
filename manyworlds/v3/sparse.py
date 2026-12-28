"""An addressable score archive without identities for omitted inactive traces.

Each position remains present, including a one-byte tombstone for every zero
ballot. Lookup by position is exact. A missing ID cannot establish membership.
"""
from hashlib import sha256

from ..model import require,uint,load_json,identity
from .archive import OVERHEAD
from .compressed import compress,order,unpack

MAGIC=b"MW3S\x01"


def serialize(enc,kept):
    indices=set(kept)
    require(len(indices)==len(kept) and all(uint(i,len(enc.rows)-1) for i in kept),"bad positions")
    prefix=MAGIC+enc.head[5:]
    data=prefix+b"".join(enc.raw[i] if i in indices else
                         enc.compact[i] if r else b"\0" for i,r in enumerate(enc.rows))
    return data+sha256(data).digest()


def build(enc,cap=None,utility="pivotal",limit=500000):
    require(uint(limit,2**63-1),"work limit")
    data=compress(serialize(enc,[]))
    if cap is None:
        cap=len(data)
    require(uint(cap,2**63-1),"cap")
    if len(data)>cap:
        return None,dict(status="unresolved",reason="sparse index exceeds cap",required=len(data),cap=cap)
    chosen=[]
    trials=0
    if cap>len(data) and limit:
        for i in order(enc,utility):
            if trials>=limit:
                break
            trials+=1
            candidate=compress(serialize(enc,chosen+[i]))
            if len(candidate)<=cap:
                chosen.append(i)
                data=candidate
    require(len(data)<=cap and unpack(data)==serialize(enc,chosen),"sparse envelope")
    known=sum(r is not None or i in chosen for i,r in enumerate(enc.rows))
    return data,dict(status="complete",bytes=len(data),cap=cap,kept=sorted(chosen),records=len(enc.rows),
                     raw_bytes=sum(len(enc.raw[i])-9 for i in chosen),utility=utility,utility_optimal=False,
                     selection_states=trials,digest=sha256(data).hexdigest(),gzip=True,
                     original_ids_known=known,original_ids_omitted=len(enc.rows)-known,
                     addressing="position, plus known IDs only")


def decode(model,body):
    require(body.startswith(MAGIC) and len(body)>=OVERHEAD and sha256(body[:-32]).digest()==body[-32:],
            "damaged sparse archive")
    require(body[5:37].hex()==model.fingerprint,"wrong model")
    source=body[37:69].hex()
    n=int.from_bytes(body[69:73],"big")
    require(n<=len(body)-OVERHEAD,"invalid record count")
    offset=73
    ids=[]
    rows=[]
    raw={}
    def take(size):
        nonlocal offset
        require(offset+size<=len(body)-32,"truncated sparse record")
        start=offset
        offset+=size
        return body[start:offset]
    for i in range(n):
        tag=take(1)[0]
        if tag==0:
            tid=row=None
        elif tag==1:
            tid=take(16).hex()
            s=take(1)[0]
            h,w=divmod(take(1)[0],64)
            require(identity(tid,32) and s<len(model.services) and h<3 and w,"invalid active ballot")
            row=s,h,w
        elif tag==2:
            a,b=int.from_bytes(take(4),"big"),int.from_bytes(take(4),"big")
            x=dict(traces=load_json(take(a)),logs=load_json(take(b)))
            names,ballots=model.encode([x])
            tid,row=names[0],ballots[0]
            raw[i]=x
        else:
            raise ValueError("unknown sparse tag")
        ids.append(tid)
        rows.append(row)
    known=[s for s in ids if s is not None]
    require(len(known)==len(set(known)) and offset==len(body)-32,"duplicate ID or trailing sparse data")
    return source,ids,rows,raw
