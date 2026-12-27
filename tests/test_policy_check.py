"""Test the boundary between original and retained trace positions."""
from collections import Counter
from copy import deepcopy
import unittest

from experiments.io import labels, read, stream
from manyworlds.v2.model import Model
from round2.challenge import DATA, WEIGHTS
from round2.native import Kernel, Reference
from round2.policy_check import compare, masks
from round2.records import DEST, METHODS, archived


class PolicyCheck(unittest.TestCase):
    def test_original_positions_survive_intersection(self):
        positions = [0, 16, 47]
        bits = [1 << i for i in positions]
        self.assertEqual(list(masks(positions)), [0, *bits, 1 + bits[1], 1 + bits[2], bits[1] + bits[2]])
        occupied = sum(bits)
        self.assertEqual({m & occupied for m in masks(range(48))}, set(masks(positions)))
        self.assertEqual(list(masks([])), [0])

    def test_first_actual_window_and_tampering(self):
        key, obs = next(stream(DATA, "test"))
        record = next(archived(DEST, "trials"))
        self.assertEqual(record["id"], key)
        model = Model.read(WEIGHTS)
        spec = read(WEIGHTS)
        truth = labels(DATA, "test")[key]
        ref, fast = Reference(), Kernel()

        def run(r):
            counters = {name: Counter() for name in METHODS}
            compare(obs, model, spec, ref, fast, truth, r, counters)
            return counters

        result = run(record)
        self.assertEqual(sum(x["scores"] for x in result.values()), 1177 * 6 * 20)
        self.assertEqual(result["archive"]["changed_labels"], 0)
        for edit in ("bytes", "stable_wrong", "disagreements"):
            bad = deepcopy(record)
            item = bad["methods"]["archive"]
            if edit == "bytes":
                item[edit] += 1
            elif edit == "stable_wrong":
                item[edit] = not item[edit]
            else:
                item[edit][2] += 1
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                run(bad)
