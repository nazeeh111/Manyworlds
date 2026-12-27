import copy
from pathlib import Path
import tempfile
import unittest

from experiments.io import read
from manyworlds.model import Model,Invalid
from manyworlds.otlp import assemble,requests,write_requests
from manyworlds.retention import retain


class CollectorBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=read("examples/incident.json")
        cls.m=Model.read("weights/joint.json")

    def test_mixed_exports(self):
        traces=[g for o in self.x for g in o["traces"]["resourceSpans"]]
        logs=[g for o in self.x for g in o["logs"]["resourceLogs"]]
        # Break the first trace in two. Interleave scopes and resources in
        # subsequent requests. Keep log IDs unrelated to delivery order.
        merged=assemble([{"resourceSpans":traces[:2]},{"resourceSpans":traces[2:]}],
                        [{"resourceLogs":logs}])
        self.assertEqual(self.x,merged)
        rows,receipt=retain(self.m,merged)
        self.assertEqual(receipt,read("examples/example.json")["retention"])
        self.assertEqual(rows,read("examples/retained.json"))

    def test_multiple_trace_ids_in_one_scope(self):
        traces=[g for o in self.x for g in o["traces"]["resourceSpans"]]
        by={}
        for g in traces:
            service=g["resource"]["attributes"][0]["value"]["stringValue"]
            group=by.setdefault(service,dict(resource=g["resource"],schemaUrl="https://example.org/1",
                                             scopeSpans=[{"scope":{"name":"example"},"spans":[]}]))
            group["scopeSpans"][0]["spans"]+=g["scopeSpans"][0]["spans"]
        events=assemble([{"resourceSpans":list(by.values())}],[o["logs"] for o in self.x])
        ids,votes=self.m.encode(events)
        old_ids,old_votes=self.m.encode(self.x)
        self.assertEqual(dict(zip(ids,votes)),dict(zip(old_ids,old_votes)))
        self.assertTrue(all(g["schemaUrl"]=="https://example.org/1" for o in events for g in o["traces"]["resourceSpans"]))

    def test_no_orphan_silently_dropped(self):
        with self.assertRaises(Invalid):
            assemble([self.x[0]["traces"]],[self.x[1]["logs"]])
        bad=copy.deepcopy(self.x[0]["logs"])
        bad["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0].pop("traceId")
        with self.assertRaises(Invalid):
            assemble([self.x[0]["traces"]],[bad])
        with self.assertRaises(Invalid):
            assemble([],[])

if __name__=="__main__":
    unittest.main()
