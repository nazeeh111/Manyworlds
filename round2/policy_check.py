"""Post-trial check of every retained input, with a fresh raw-trace reference.

No selector runs here. Reference masks use original trace ordinals, so the
intersection of a deletion and a retained set is an ordinary bitwise AND.
"""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

from experiments.io import labels, read, sha, stream, write
from manyworlds.v2.model import Model
from .challenge import DATA, WEIGHTS
from .native import Kernel, Reference
from .records import DEST, METHODS, archived, ensure


def masks(positions):
    yield 0
    for i in positions:
        yield 1 << i
    for i, j in combinations(positions, 2):
        yield (1 << i) | (1 << j)


def price(unit):
    return sum(len(json.dumps(unit[k], ensure_ascii=False, separators=(",", ":"),
                              allow_nan=False).encode("utf-8")) for k in ("traces", "logs"))


def compare(obs, model, spec, reference, kernel, truth, trial, totals):
    n, c = len(obs), len(model.services)
    prices = list(map(price, obs))
    ensure(n == 48 and trial["price"] == prices and trial["bytes"] == sum(prices), "body costs")
    ensure(trial["truth"] == truth["service"] and set(trial["methods"]) == set(METHODS), "trial header")
    _, rows = model.encode(obs)
    empty = (0,) * (model.width * c)
    original = list(masks(range(n)))
    for name in METHODS:  # full comes first
        r = trial["methods"][name]
        keep = r["keep"]
        tag = trial["id"] + " " + name
        ensure(keep == sorted(set(keep)) and all(0 <= j < n for j in keep), "ordinals " + tag)
        ensure(name != "full" or keep == list(range(n)), "partial full baseline")
        cost = sum(prices[j] for j in keep)
        ensure(cost == r["bytes"] and (r["cap"] is None or cost <= r["cap"]), "charge " + tag)
        ensure(len(set(keep).intersection(truth["injected_indices"])) == r["injected_kept"], "recall " + tag)

        # Evaluate every distinct local mask directly from surviving spans and logs.
        raw, visits = reference.worlds(spec, [obs[j] for j in keep])
        offsets = {d: c * i for i, d in enumerate(masks(keep))}
        ensure(len(raw) == c * len(offsets), "missing masks " + tag)
        retained = sum(1 << j for j in keep)
        projected = kernel.worlds(model, [row if i in keep else empty for i, row in enumerate(rows)])
        ensure(len(projected) == len(original) * c, "batch shape " + tag)
        winners = []
        for i, d in enumerate(original):
            offset = offsets[d & retained]
            scores = raw[offset:offset + c]
            if scores != projected[i * c:(i + 1) * c]:
                raise ValueError(f"score discrepancy in {tag} for deletion {d:#x}")
            winners.append(scores.index(max(scores)))

        w = winners[0]
        positive = raw[w] > 0
        correct = positive and model.services[w] == truth["service"]
        depth = min((d.bit_count() for d, label in zip(original, winners) if label != w), default=3)
        failed = depth == 3 and not correct
        if name == "full":
            baseline = winners
            base_correct, base_failed = correct, failed
        changes = [0, 0, 0]
        for d, a, b in zip(original, winners, baseline, strict=True):
            if a != b:
                changes[d.bit_count()] += 1
        expected = dict(scores=raw[:c], label=model.services[w], positive=positive, depth=depth,
                        correct=correct, stable_correct=depth == 3 and correct, stable_wrong=failed,
                        disagreements=changes)
        for key, value in expected.items():
            ensure(value == r[key], "outcome " + tag + " " + key)
        totals[name].update(cases=1, bytes=cost, local_masks=len(offsets), fresh_survivors=visits,
                            original_masks=len(original), scores=len(projected), correct=int(correct),
                            stable_correct=int(depth == 3 and correct), stable_wrong=int(failed),
                            new_stable_wrong=int(failed and not base_failed),
                            correct_to_stable_wrong=int(failed and base_correct),
                            stable_wrong_lost=int(base_failed and not failed),
                            changed_labels=sum(changes), unsupported=int(not positive))


def run():
    model, spec = Model.read(WEIGHTS), read(WEIGHTS)
    reference, kernel = Reference(), Kernel()
    truth = labels(DATA, "test")
    totals = {name: Counter() for name in METHODS}
    for i, ((key, obs), trial) in enumerate(zip(stream(DATA, "test"), archived(DEST, "trials"), strict=True), 1):
        ensure(key == trial["id"], "inconsistent case")
        compare(obs, model, spec, reference, kernel, truth[key], trial, totals)
        if i % 32 == 0:
            print("Verified", i, "windows for each of", len(METHODS), "policies.", flush=True)
    return dict(model=sha(WEIGHTS), trials=sha(DEST / "trials.jsonl.gz"), methods=totals,
                totals={k: sum(x[k] for x in totals.values()) for k in
                        ("local_masks", "fresh_survivors", "original_masks", "scores")},
                score_mismatches=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".work/policy-check.json"))
    args = parser.parse_args()
    result = run()
    write(args.out, result)
    print(result["totals"])
