# Two missing traces change the diagnosis

In the 201st new incident, the workload injected extra computation into **dispatch** on traces 25, 27 and 29. A separate background delay hit dispatch on trace 9. Trace 29 also had unrelated work at stock. The control-plane record is available for scoring. None of these assignments enters the model.

Here are the four relevant rows from the [complete deletion table](worlds.csv). Positions in this explanation and that CSV start at 1. Machine-readable index arrays in the source data and the [archive receipt](receipt.json) start at 0.

| Traces removed | Dispatch | Stock | Winner |
|---|---:|---:|---|
| None | 1,355 | 628 | dispatch |
| 9 | 966 | 628 | dispatch |
| 25 | 980 | 628 | dispatch |
| 9 and 25 | 591 | 628 | stock |

**48 out of 48** single deletions preserved the diagnosis. Exactly **one of 1,128** pairs changed it. All six service scores were recomputed from the surviving raw spans and logs on every pass. The minimum is two.

The latency votes for dispatch on traces 9, 25, 27, 29 and 36 were 389, 375, 301, 280 and 10. The warning on trace 21 contributes 487 to a separate pool. After removing 9 and 25, latency still leads that warning at 591. Stock keeps 337 + 224 + 67 = 628. Trace 9 was a background delay, which shows why a minimal reversal should not be interpreted as a list of the injected requests.

## Check the claim

Run from the repository root with Python 3.12. The checkers use only the standard library.

```sh
python3 -m manyworlds.v2 audit v2/examples/incident.json --budget 2
python3 check_v2.py v2/weights/joint.json v2/examples/incident.json v2/examples/proof.json --budget 2
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json v2/examples/receipt.json --budget 2 --minimum
```

The [archive](archive.json) contains traces 9, 25, 27, 29, 33 and 44. Their canonical OTLP request bodies cost **14,604 of 106,518 bytes**. The same labels survive every allowed deletion, including after an arbitrary subset of the other 42 traces returns. Nine explicit failing completions provide a matching lower bound on the price. The canonical receipt adds 500 bytes if stored. The human-readable JSON files include indentation and have different file sizes.

## Rebuild from the two OTLP streams

Use a fresh output directory. The archive process groups observations by trace ID and preserves linked logs.

```sh
python3 -m manyworlds.v2 otlp v2/examples/otlp/traces.jsonl \
  --logs v2/examples/otlp/logs.jsonl --out .work/replayed \
  --receipt .work/replayed/receipt.json
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json .work/replayed/receipt.json --budget 2 --minimum
```

Optionally run `z3 v2/examples/replay.smt2`. In order, the six expected answers are `sat unsat sat unsat unsat unsat`. They establish the base scores, absence of a smaller reversal, the witness, its uniqueness among pairs, the restoration property and the price lower bound given the independently validated omissions.

[Audit argument](../../docs/audit-v2.md) · [Minimum archive proof](../../docs/restore.md) · [Original case metadata](case.json)
