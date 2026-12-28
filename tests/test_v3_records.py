"""Tests with a captured intervention and an ID-preserving, mixed archive."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest

import check_v3
import check_counts
from experiments.io import read
from manyworlds.model import Invalid,digest
from manyworlds.v3 import Model,audit,label,paths,spectrum
from manyworlds.v3.archive import Encoder,decode,importance
from manyworlds.v3.reverse import reverse_pivotal
from manyworlds.v3.outages import diagram,distribution,group_paths


class RealTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=read("v3/weights/deployed.json")
        cls.model=Model.from_dict(cls.spec)
        cls.x=Path("v3/examples/0469")
        cls.obs=read(cls.x/"incident.json")
        cls.enc=Encoder(cls.model,cls.obs)

    def test_tie_and_minimum(self):
        m=self.model
        z=audit(m,self.obs,2)
        self.assertEqual(z,read(self.x/"proof.json"))
        self.assertEqual(z["after_scores"][3:5],[87,87])
        self.assertEqual(z["after"],"dispatch")
        self.assertEqual(audit(m,self.obs,1)["status"],"stable")
        counts=spectrum(m,self.enc.rows)["counts"]
        out=check_counts.verify(self.spec,self.obs,z,2)
        self.assertEqual(counts,out["counts"])
        self.assertEqual(check_v3.verify(self.spec,self.obs,z,2)["counts"],counts)
        self.assertEqual(counts[3][2],1)
        for target,cut in paths(m,self.enc.rows)[1].items():
            remaining=[r for j,r in enumerate(self.enc.rows) if j not in cut]
            self.assertEqual(label(m.scores(remaining)),target)
            self.assertEqual(len(cut),out["distances"][-1 if target is None else target])
        for altered in [dict(budget=True),dict(deleted=z["deleted"][:1]),dict(after="charge"),
                        dict(incident="wrong"),dict(certified_through=2),dict(status="stable")]:
            with self.assertRaises(ValueError):
                check_counts.verify(self.spec,self.obs,dict(z,**altered),2)

    def test_unresolved(self):
        z=audit(self.model,[],2)
        self.assertEqual(z["status"],"unresolved")
        self.assertIsNone(z["certified_through"])
        self.assertTrue(check_counts.verify(self.spec,[],z,2)["valid"])
        data,r=self.enc.build(self.enc.minimum-1)
        self.assertIsNone(data)
        self.assertEqual(r["status"],"unresolved")
        self.assertEqual(r["required"],959)
        data,meta=self.enc.build(self.enc.minimum+5000,0,"score")
        self.assertFalse(meta["utility_optimal"])
        self.assertEqual(decode(self.model,data)[2],self.enc.rows)

    def test_mixed_and_raw(self):
        frame=(self.x/"retained.mw").read_bytes()
        policy=Encoder(self.model,self.obs)
        policy._values=importance(reverse_pivotal(self.model,policy.rows))
        rebuilt,info=policy.build(20435)
        self.assertEqual(rebuilt,frame)
        self.assertTrue(info["utility_optimal"])
        source,ids,rows,stored=decode(self.model,frame,info["digest"])
        self.assertEqual(source,digest(self.obs))
        self.assertEqual(ids,self.enc.ids)
        self.assertEqual(rows,self.enc.rows)
        self.assertEqual(stored,{i:self.obs[i] for i in info["kept"]})
        for k in ([],[42],[43],[42,43],[0,2,3,8,12],list(range(len(rows)))):
            values=self.model.scores([v for i,v in enumerate(rows) if i not in k])
            fresh=self.model.encode([v for i,v in enumerate(self.obs) if i not in k])[1]
            self.assertEqual(values,self.model.scores(fresh))
        with self.assertRaises(ValueError):
            check_v3.verify_archive(self.spec,self.obs,frame,len(frame)-1)

    def test_detect_tampering(self):
        frame=(self.x/"index.mw").read_bytes()
        for invalid in (frame[:-1],frame+b"0",b"X"+frame[1:]):
            with self.assertRaises(Invalid):
                decode(self.model,invalid)
        # A self-contained checksum is insufficient against a changed ballot.
        j=next(i for i,r in enumerate(self.enc.rows) if r)
        position=73+sum(map(len,self.enc.compact[:j+1]))-1
        bad=bytearray(frame[:-32])
        bad[position]=bad[position]^2 if (bad[position]&63)!=2 else bad[position]^1
        altered=bytes(bad)+sha256(bad).digest()
        self.assertNotEqual(decode(self.model,altered)[2],self.enc.rows)
        with self.assertRaisesRegex(Invalid,"digest"):
            decode(self.model,altered,sha256(frame).hexdigest())
        with self.assertRaises(ValueError):
            check_v3.verify_archive(self.spec,self.obs,altered,len(altered))
        with self.assertRaises(ValueError):
            check_v3.verify_archive(self.spec,self.obs[::-1],frame,len(frame))
        other=Model.read("v3/paired/weights/deployed.json")
        with self.assertRaises(Invalid):
            decode(other,frame)
