from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import json

import check_v3
import check_sparse
from manyworlds.v3 import sparse
from experiments.io import read
from manyworlds.v3 import Model
from manyworlds.v3.archive import Encoder,decode
from manyworlds.v3.compressed import compress,budgeted,unpack


class ActualLimit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=read("v3/paired/weights/deployed.json")
        cls.m=Model.from_dict(cls.spec)
        cls.case=Path("v3/paired/example")
        cls.x=read(cls.case/"incident.json")
        cls.enc=Encoder(cls.m,cls.x)

    def test_binary_ceiling(self):
        enc=self.enc
        minimum=len(compress(enc.serialize([])))
        frame,missing=budgeted(enc,minimum-1)
        self.assertIsNone(frame)
        self.assertEqual(missing["status"],"unresolved")
        for cap in (minimum,minimum+1,1500,1900,4000,200000):
            frame,res=budgeted(enc,cap)
            self.assertLessEqual(len(frame),cap)
            self.assertEqual(sha256(frame).hexdigest(),res["digest"])
            self.assertEqual(unpack(frame),enc.serialize(res["kept"]))
            self.assertEqual(decode(self.m,unpack(frame,res["digest"]))[2],enc.rows)
            self.assertEqual(check_v3.read_frame(self.spec,self.x,unpack(frame))[1],res["kept"])
        self.assertEqual(len(res["kept"]),48)

    def test_rejected(self):
        data,_=budgeted(self.enc,2000)
        for payload in (data[:-1],data+data,data+b"\n",data[:3]+b"bad"):
            with self.assertRaises(ValueError):
                unpack(payload)
        with self.assertRaises(ValueError):
            unpack(data,maximum=30)
        with self.assertRaises(ValueError):
            unpack(data,"ff"*32)

    def test_sparse_tombstones_and_changed_ballots(self):
        data,meta=sparse.build(self.enc,840)
        self.assertLessEqual(len(data),840)
        body=unpack(data)
        source,ids,rows,raw=sparse.decode(self.m,body)
        self.assertEqual(rows,self.enc.rows)
        self.assertEqual(len(rows),48)
        self.assertEqual(meta["original_ids_omitted"],ids.count(None))
        self.assertTrue(all((ids[i] is not None)==(r is not None or i in raw) for i,r in enumerate(rows)))
        check_sparse.verify(self.spec,self.x,data,840)
        # The checker must reject a recomputed checksum after an attacker
        # changes one of the stored votes.
        frame,_=sparse.build(self.enc)
        plain=bytearray(unpack(frame)[:-32])
        active=next(i for i,r in enumerate(rows) if r)
        plain[73+active+18]^=1
        damaged=compress(bytes(plain)+sha256(plain).digest())
        with self.assertRaisesRegex(ValueError,"wrong ballot"):
            check_sparse.verify(self.spec,self.x,damaged,2000)
        with self.assertRaises(ValueError):
            check_sparse.verify(self.spec,self.x,data,len(data)-1)
        none,info=sparse.build(self.enc,10)
        self.assertIsNone(none)
        self.assertEqual(info["status"],"unresolved")

    def test_cli(self):
        Path(".work").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=".work",ignore_cleanup_errors=True) as directory:
            out=Path(directory)/"archive.gz"
            def call(*args,expected=0):
                p=subprocess.run([sys.executable,"-BS","-m","manyworlds.v3",*args],
                                 capture_output=True,text=True)
                self.assertEqual(p.returncode,expected,p.stderr)
                return json.loads(p.stdout) if p.stdout else None
            incident=self.case/"incident.json"
            self.assertEqual(call("retain",incident,"--out",out,"--bytes","10","--gzip",expected=2)["status"],"unresolved")
            self.assertFalse(out.exists())
            meta=call("otlp",self.case/"otlp/traces.jsonl","--logs",self.case/"otlp/logs.jsonl",
                      "--bytes","1800","--gzip","--out",out)
            self.assertEqual(meta["bytes"],out.stat().st_size)
            pred=call("predict",out,"--archive","--expected",meta["digest"],"--drop","18","22")
            self.assertEqual(pred["diagnosis"],"charge")
            call("verify",incident,"--proof",self.case/"proof.json","--budget","2",
                 "--frame",out,"--bytes",str(meta["bytes"]-1),expected=2)
            reply=call("verify",incident,"--proof",self.case/"proof.json","--budget","2",
                       "--frame",out,"--bytes",str(meta["bytes"]))
            self.assertEqual(reply["archive"]["stored_sha256"],meta["digest"])
            call("retain",incident,"--out",out,expected=2)
            self.assertEqual(meta["digest"],sha256(out.read_bytes()).hexdigest())


if __name__=="__main__":
    unittest.main()
