#!/usr/bin/env python3
"""Independent verification of a sparse position archive against original OTLP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import zlib

from checker import check,raw,read,number,validate_observations
from check_v3 import cast,spec


def verify(m,obs,payload,cap):
    spec(m)
    ids=validate_observations(obs)
    check(number(cap,0,2**63-1) and len(payload)<=cap,"archive exceeds stated cap")
    reader=zlib.decompressobj(31)
    maxsize=105+sum(19+len(raw(o)) for o in obs)
    try:
        data=reader.decompress(payload,maxsize+1)
    except zlib.error as exc:
        raise ValueError("gzip decoding failed") from exc
    check(len(data)<=maxsize and reader.eof and not reader.unused_data,"bad compression")
    head=b"MW3S\1"+sha256(raw(m)).digest()+sha256(raw(obs)).digest()+len(ids).to_bytes(4,"big")
    check(data.startswith(head) and sha256(data[:-32]).digest()==data[-32:],"wrong binding or checksum")
    i=len(head)
    known=0
    keep=[]
    for j,(tid,o) in enumerate(zip(ids,obs,strict=True)):
        vote=cast(m,o)
        tag=data[i]
        if tag==2:
            a,b=raw(o["traces"]),raw(o["logs"])
            segment=b"\2"+len(a).to_bytes(4,"big")+len(b).to_bytes(4,"big")+a+b
            known+=1
            keep.append(j)
        elif vote is None:
            segment=b"\0"
        else:
            s,h,w=vote
            segment=b"\1"+bytes.fromhex(tid)+bytes([s,64*h+w])
            known+=1
        check(data[i:i+len(segment)]==segment,"wrong ballot or missing active ID")
        i+=len(segment)
    check(i==len(data)-32,"bad record count")
    return dict(valid=True,positions=len(ids),original_ids_known=known,omitted_ids=len(ids)-known,
                retained=[j+1 for j in keep],stored_bytes=len(payload),stored_sha256=sha256(payload).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("weights")
    p.add_argument("incident")
    p.add_argument("file",type=Path)
    p.add_argument("--cap",type=int,required=True)
    a=p.parse_args()
    try:
        print(json.dumps(verify(read(a.weights),read(a.incident),a.file.read_bytes(),a.cap)))
    except (TypeError,ValueError,KeyError,IndexError,OSError,OverflowError,AttributeError) as err:
        p.exit(2,"cannot verify sparse archive: "+str(err)+"\n")
