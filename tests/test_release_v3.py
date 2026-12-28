from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import unittest

import check_v3
from experiments.io import read
from manyworlds.model import digest,index,parse
from manyworlds.otlp import assemble,requests
from manyworlds.v3 import Model,audit
from manyworlds.v3.__main__ import ordered_groups
from manyworlds.v3.archive import decode
from manyworlds.v3.collector import rule,screen,selection
from manyworlds.v3.outages import diagram,distribution,group_paths
from paired.configure import check_config
from paired.transcode import words


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=Model.read("v3/paired/weights/deployed.json")
        cls.spec=read("v3/paired/weights/deployed.json")
        cls.folder=Path("v3/paired/example")
        cls.obs=read(cls.folder/"incident.json")

    def test_example_and_order(self):
        m=self.m
        q=read(self.folder/"groups.json")
        g=diagram(m,m.encode(self.obs)[1],ordered_groups(q,digest(self.obs)))
        expected=read(self.folder/"outages.json")
        self.assertEqual(expected["paths"],group_paths(g))
        self.assertEqual(expected["counts"],distribution(g))
        self.assertEqual(expected["nodes"],len(g["nodes"]))
        for order in (q["order"][1:],q["order"]*2,["missing"]+q["order"][1:]):
            with self.assertRaises(ValueError):
                ordered_groups(dict(q,order=order),digest(self.obs))
        for positions,name in (([], "catalog"),([18],"catalog"),([22],"catalog"),
                               ([18,22],"charge"),([11,18,22],"catalog"),([15,18,22],"catalog")):
            left=[x for i,x in enumerate(self.obs,1) if i not in positions]
            self.assertEqual(name,audit(m,left)["diagnosis"])

    def test_file_filter_and_missing_data(self):
        x=assemble(requests(self.folder/"otlp/traces.jsonl"),requests(self.folder/"otlp/logs.jsonl"))
        self.assertEqual(x,self.obs)
        p=check_config()
        self.assertEqual(p,rule(self.m))
        t=p["threshold_bin"]
        cells=[index(i,j,0,0,0,0) for i in range(t) for j in range((t-1)//3+1)]
        self.assertEqual(len(cells),p["zero_cells"])
        self.assertTrue(all(self.m.votes[i]==0 for i in cells))
        chosen=[o["traces"] for o in x if selection(p,o)[0]]
        frame,info=screen(self.m,x,chosen)
        self.assertTrue(info["selected_checked"])
        self.assertEqual(decode(self.m,frame,info["digest"])[2],self.m.encode(x)[1])
        check_v3.verify_archive(self.spec,x,frame,len(frame))
        with self.assertRaisesRegex(ValueError,"Keep the full spool"):
            screen(self.m,x,chosen[1:])

    def test_log_only_warning(self):
        # Alter one real trace to lie strictly below all thresholds, with a
        # warning on a single worker and no span error, then remove the log.
        p=rule(self.m)
        obs=deepcopy(self.obs[0])
        first=obs["traces"]["resourceSpans"][0]
        for resource in obs["traces"]["resourceSpans"]:
            span=resource["scopeSpans"][0]["spans"][0]
            span["status"]={"code":1}
            span["endTimeUnixNano"]=str(int(span["startTimeUnixNano"])+1)
        span=first["scopeSpans"][0]["spans"][0]
        warning=dict(traceId=span["traceId"],spanId=span["spanId"],severityNumber=13)
        obs["logs"]={"resourceLogs":[dict(resource=first["resource"],scopeLogs=[dict(logRecords=[warning])])]}
        self.assertEqual(selection(p,obs),(False,True))
        self.assertIsNotNone(self.m.encode([obs])[1][0])
        self.assertEqual(screen(self.m,[obs],[])[1]["restored_by_logs"],1)
        warning["severityNumber"]=12
        self.assertEqual(selection(p,obs),(False,False))
        self.assertIsNone(self.m.encode([obs])[1][0])
        name=parse(obs)[1][0][0]
        span["endTimeUnixNano"]=str(int(span["startTimeUnixNano"])+p["latency_ns"][name])
        self.assertTrue(selection(p,obs)[0])

    def test_bad_protobuf(self):
        self.assertEqual(list(words(b"\x0a\x02ok")),[(1,b"ok")])
        for payload in (b"\x00",b"\x0a\x05a",b"\x0b",b"\x80"*11):
            with self.assertRaises(ValueError):
                list(words(payload))


if __name__=="__main__":
    unittest.main()
