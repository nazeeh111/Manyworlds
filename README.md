# Manyworlds

**Which missing traces would change the diagnosis?** Manyworlds is an open-weight service classifier that finds a smallest reversal, proves stability through a deletion budget, or returns unresolved. Its archive optimizer minimizes OpenTelemetry body bytes while preserving each diagnosis through two deletions, even when any subset of the discarded traces returns. A winning score that was positive must stay positive.

[**Try the replay**](https://nazeeh111.github.io/Manyworlds/) · [Download the audit kit](https://github.com/nazeeh111/Manyworlds/releases/tag/v2.0.0) · [Open weights](v2/weights/README.md) · [Results](docs/results-v2.md) · [Reproduce](docs/reproduce-v2.md)

[![Incident 0200. Dispatch scores 1,355, 966 and 980 before the joint removal. Removing traces 9 and 25 drops dispatch to 591 and stock wins at 628.](docs/pair-v2.svg)](https://nazeeh111.github.io/Manyworlds/#case/0200)

In [incident 0200](v2/examples/README.md), all 48 single deletions kept dispatch first. Of 1,128 possible pairs, **only traces 9 and 25** reversed the answer. One was a background delay and the other carried the injected fault. A reversal explains what the model depended on. It cannot tell you which requests caused the outage.

[Try trace 9, trace 25 and both](https://nazeeh111.github.io/Manyworlds/#case/0200) · [Inspect all 1,177 states](v2/examples/worlds.csv) · [Verify the price of six retained traces](https://nazeeh111.github.io/Manyworlds/#archive/0200)

## Check the example

Use Python 3.12. Inference, the portable archive optimizer and both standalone checkers need only the standard library.

```sh
git clone https://github.com/nazeeh111/Manyworlds.git
cd Manyworlds
python3 -m manyworlds.v2 audit v2/examples/incident.json --budget 2
python3 check_v2.py v2/weights/joint.json v2/examples/incident.json v2/examples/proof.json --budget 2
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json v2/examples/receipt.json --budget 2 --minimum
```

Expect a two-trace reversal with a certified safe depth of one and a verified minimum of **14,604 out of 106,518 bytes**. Run `python3 verify_v2.py` to reconcile the release records. [Use the Python API](v2/README.md) or [start from separate OTLP streams](v2/otel/README.md).

## What held up

We [published the evaluation plan and weights](https://github.com/nazeeh111/Manyworlds/commit/0a47d14ad4945dc6c6e7588902fce150336c55f4) before collecting 768 new incidents on a local six-worker store. The [independent oracle](experiments/reference2.cpp) re-encoded surviving traces for all 36,864 singleton deletions and 866,304 pairs. All **5,423,616** integer score comparisons matched, including the original windows.

| Policy | Bytes kept | Correct / 768 | Stable correct | Stable failures | Verify µs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full telemetry | 100.00% | 705 | 524 | 5 | 1.96 |
| Minimum archive | 11.54% | 705 | 524 | 5 | 0.68 |
| Manyworlds, 20% cap | 19.22% | 705 | 534 | 7 | 0.95 |
| UniSage adapter, 20% cap | 19.19% | 509 | 262 | 11 | 0.90 |
| Error-first tail, 20% cap | 19.19% | 524 | 234 | 8 | 0.89 |
| Uniform, 20% cap | 19.19% | 402 | 70 | 32 | 0.70 |
| Head at 20% probability | 20.02% | 409 | 88 | 28 | 0.71 |
| Static Collector rule | 20.41% | 558 | 393 | 9 | 0.99 |

Verification times are median elapsed microseconds from encoded votes. Selection and decoding cost extra. The [timing breakdown](docs/results-v2.md#verification-cost) compares optimized batching and measures CPU time separately.

**Every stable mistake counts as a failure.** The full stream in [case 0390](https://nazeeh111.github.io/Manyworlds/#case/0390) led the model to blame quote. No permitted deletion fixed it. The injected fault was in dispatch.

Retention itself can hide a mistake. In [case 0333 at 20%](https://nazeeh111.github.io/Manyworlds/#results/mw_20/0333), catalog was already wrong. Dropping trace 15 from the full stream revealed the correct answer, charge. The capped stream kept catalog first under every removal. In [case 0250 at 10%](https://nazeeh111.github.io/Manyworlds/#results/mw_10/0250), retention turned a correct diagnosis into a stable error.

The minimum archives retained 9,150,196 of 79,316,384 OTLP body bytes. Every winning label survived the allowed deletions, even after **any subset of the discarded traces returned**. Keeping the optional price receipts adds 1,303,805 bytes, bringing the total to 13.18%. At a strict 20% cap the original diagnoses still matched, but 1,229 deletion outcomes changed. Both methods inspect the whole incident before discarding records.

[Compare storage ceilings](https://nazeeh111.github.io/Manyworlds/#results) · [Download the measurements](v2/results/policies.csv) · [Inspect all five stable failures](v2/results/challenge.json)

## How it works

1. **Learn trace-local votes.** A small neural network scores evidence within one trace and its linked logs. Three trained networks compile into one 4,609-entry integer table. Each service pools latency, warning and failure evidence separately.
2. **Train for a cheap proof.** The loss gives the attacker one shared deletion budget across all three channels. The [auditor](docs/audit-v2.md) either closes the case with a bound, replays a minimum witness, or branches where the evidence actually overlaps. Paths that have removed identical vote multisets can rejoin.
3. **Prove what can be discarded.** The [archive checker](docs/restore.md) reconstructs adverse restorations and solves a separate minimum-cost hitting set. An optional [native implementation](docs/obstructions.md) searches and collects proof evidence together. It matched all 768 minimum prices and chose different, equally cheap traces in 105 cases.

V2 got **26 more diagnoses right than v1** on the same 768 windows. Compared with three-channel accuracy-only training, the joint model tied at 705 correct, needed fallback search in five cases instead of 12, and made one additional stable mistake. Bounded search and a batched verifier using the same quick bound both took a median 1.96 µs. [Full ablations and timings](docs/results-v2.md#training-for-verification)

## Beyond the local store

A [separate retrospective test](docs/transfer-results.md) used 49 later Online Boutique and TrainTicket incidents from Nezha. A separately fitted readout got 34 right and made seven stable mistakes. The frozen Relay table with a fixed mapping got 33 right. The limited transfer and failure cases matter when considering deployment. This release predicts one service from a fixed roster and has no healthy class.

[Research and alternatives](docs/research-v2.md) · [Data and provenance](v2/data/README.md) · [Evidence index](v2/results/README.md) · [Release checks](reviews/v2-release.md) · [Version 1 replay](https://nazeeh111.github.io/Manyworlds/v1.html) · [Original release](https://github.com/nazeeh111/Manyworlds/tree/v1.0.0)

Original code, weights and Relay captures use the [MIT license](LICENSE). [Nezha](v2/data/NEZHA-LICENSE), [RCAEval](data/RCALICENSE) and [Public Sans](web/assets/OFL.txt) retain their notices. The [UniSage adapter](experiments/unisage.py) loads pinned upstream code separately.
