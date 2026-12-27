"""Proof binding, exact restoration, observed OTLP, invalid states and limits."""
import copy
import unittest

import check_v2
from check_archive import Verifier
from experiments.io import read, stream
from manyworlds.model import Invalid
from manyworlds.v2.audit import audit
from manyworlds.v2.archive import retain
from manyworlds.v2.model import Model


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=read("v2/weights/joint.json")
        cls.model=Model.from_dict(cls.m)
        cls.obs=read("examples/incident.json")
        cls.proof=audit(cls.model,cls.obs,2)

    def test_input_binding_and_depth(self):
        result=check_v2.verify(self.m,self.obs,self.proof,2)
        self.assertTrue(result["valid"])
        self.assertEqual(result["status"],"flip")
        self.assertEqual(result["certified_through"],1)
        self.assertEqual(len(self.proof["deleted"]),2)
        for edit in [dict(incident="invalid"),dict(model="invalid"),dict(deleted=[]),
                     dict(after_scores=self.proof["scores"]),dict(budget=True),
                     dict(deleted=[self.proof["deleted"][0]]*2),dict(certified_through=2)]:
            with self.assertRaises(ValueError):
                check_v2.verify(self.m,self.obs,dict(self.proof,**edit),2)
        changed=copy.deepcopy(self.obs)
        changed[0]["logs"]["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0]["severityNumber"]=23
        with self.assertRaises(ValueError):
            check_v2.verify(self.m,changed,self.proof,2)
        with self.assertRaises(ValueError):
            check_v2.verify(self.m,self.obs,self.proof,3)

    def test_malformed(self):
        with self.assertRaises(Invalid):
            self.model.encode(self.obs+self.obs[:1])
        with self.assertRaises(Invalid):
            audit(self.model,self.obs,-1)
        with self.assertRaises(Invalid):
            Model.from_dict(dict(self.m,channels=["latency","failure","warning"]))
        bad=self.m["votes"].copy()
        bad[1]=False
        with self.assertRaises(Invalid):
            Model.from_dict(dict(self.m,votes=bad))

    def test_missing_status(self):
        key,case=next((k,x) for k,x in stream("v2/data","dev") if k=="dev-0230")
        self.assertTrue(any("status" not in g["scopeSpans"][0]["spans"][0]
                            for o in case for g in o["traces"]["resourceSpans"]))
        proof=audit(self.model,case)
        self.assertTrue(check_v2.verify(self.m,case,proof,2)["valid"])

    def test_archive_receipt(self):
        kept,info=retain(self.model,self.obs)
        self.assertTrue(info["optimal"])
        v=Verifier(self.m,self.obs,2)
        where=[j for j,x in enumerate(self.obs) if x in kept]
        proof=v.make(where,True)
        self.assertEqual(v.verify(proof,True)["bytes"],info["bytes"])
        self.assertTrue(proof["obstructions"])
        for edit in [dict(kept=[]),dict(budget=1),dict(obstructions=[]),
                     dict(obstructions=[[0,0]]),dict(minimum_bytes=False),dict(bytes=0)]:
            with self.assertRaises(ValueError):
                v.verify(dict(proof,**edit),minimum=True)
        archive,detail=retain(self.model,self.obs,2,cap=0)
        self.assertFalse(archive)
        self.assertIsNone(detail["certified_through"])

    def test_arbitrary_budget(self):
        for k in (0,1,2,3,5,9,64):
            p=audit(self.model,self.obs,k)
            self.assertTrue(check_v2.verify(self.m,self.obs,p,k)["valid"])
        empty=audit(self.model,[],3)
        self.assertEqual(check_v2.verify(self.m,[],empty,3)["certified_through"],3)


if __name__=="__main__":
    unittest.main()
