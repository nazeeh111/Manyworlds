"""Size a gzip member by writing it. Compression is not additive."""
from hashlib import sha256
import zlib

from ..model import Invalid,require,uint
from .archive import importance
from .reverse import reverse_pivotal


def compress(data):
    s=zlib.compressobj(6,zlib.DEFLATED,31)
    return s.compress(data)+s.flush()


def unpack(data,expected=None,maximum=64<<20):
    if expected is not None:
        require(sha256(data).hexdigest()==expected,"file digest mismatch")
    if not data.startswith(b"\x1f\x8b"):
        return data
    dec=zlib.decompressobj(31)
    try:
        out=dec.decompress(data,maximum+1)
    except zlib.error as exc:
        raise Invalid("invalid gzip member") from exc
    require(dec.eof and not dec.unused_data and len(out)<=maximum,"oversize, truncated or trailing gzip data")
    return out


def order(enc,utility):
    n=len(enc.rows)
    if utility=="pivotal":
        require(n<=256,"pivotal ranking is limited to 256 traces")
        values=importance(reverse_pivotal(enc.model,enc.rows))
    elif utility=="score":
        values=[0 if not r else r[2] for r in enc.rows]
    else:
        require(utility=="count","bad selection objective")
        values=[0]*n
    return sorted(range(n),key=lambda j:(-values[j],enc.costs[j],j))


def budgeted(enc,cap=None,utility="pivotal",limit=500000):
    """Try whole records in utility order. Each accepted file fits the cap."""
    require(uint(limit,2**63-1),"work limit")
    data=compress(enc.serialize([]))
    if cap is None:
        cap=len(data)
    require(uint(cap,2**63-1),"cap")
    if len(data)>cap:
        return None,dict(status="unresolved",reason="compressed index exceeds budget",cap=cap,required=len(data))
    keep=[]
    trials=0
    if cap>len(data) and limit:
        for i in order(enc,utility):
            if trials>=limit:
                break
            trials+=1
            candidate=compress(enc.serialize(keep+[i]))
            if len(candidate)<=cap:
                keep.append(i)
                data=candidate
    require(len(data)<=cap and unpack(data)==enc.serialize(keep),"compressed envelope")
    return data,dict(status="complete",cap=cap,bytes=len(data),gzip=True,kept=sorted(keep),
                     raw_bytes=sum(len(enc.raw[i])-9 for i in keep),utility=utility,
                     utility_optimal=False,selection_states=trials,records=len(enc.ids),
                     digest=sha256(data).hexdigest())
