# Manyworlds

**Which traces would have to disappear to change the diagnosis?**

Manyworlds is an open-weight service classifier with an exact deletion auditor. It finds a smallest set of traces that changes its answer, proves stability through a requested budget, or returns **unresolved**. One observation is a whole trace and its linked logs.

[**Open the interactive replay**](https://nazeeh111.github.io/Manyworlds/) · [Download](https://github.com/nazeeh111/Manyworlds/releases/latest) · [Weights](weights/README.md) · [Results](docs/results.md) · [Proof](docs/verification.md) · [Reproduce](docs/reproduce.md)

[![Charge scores 1296, 850, 864, and 418 for the full incident, removing trace 9, removing trace 10, and removing both. Only the last falls below stock at 434.](docs/incident.svg)](https://nazeeh111.github.io/Manyworlds/)

In [held-out incident 0017](examples/README.md), **all 48 single deletions kept the correct answer**. Exactly one of the 1,128 pairs changed it. Remove both traces 9 and 10 and stock beats charge by 16 points. [Inspect every score](examples/worlds.csv) or [check the proof](examples/flip.json).

## Run it locally

Use Python 3.12. Inference, the auditor and the independent checker need only the standard library.

```sh
git clone https://github.com/nazeeh111/Manyworlds.git
cd Manyworlds
python3 -m manyworlds audit examples/incident.json --budget 2
python3 checker.py weights/joint.json examples/incident.json examples/flip.json --budget 2
python3 verify.py
```

The checker should return `valid: true`, `status: flip`, and `certified_through: 1`. The [limit example](docs/reproduce.md#three-auditor-outcomes) shows what happens when the proof search runs out of work.

## What held up on later incidents

We froze [the trained model and evaluation plan](https://github.com/nazeeh111/Manyworlds/commit/6096d45c16eb06ff08a998062d37e101f578fa43) before collecting **384 new fault windows** on a six-worker local store. The [independent oracle](experiments/fresh.cpp) re-encoded every survivor for all 18,432 singleton and 433,152 pair deletions. **Zero integer score discrepancies.** [Z3](results/smt.json) also checked each claimed safe depth and witness.

| Retention on later windows | OTLP bytes | Correct / 384 | Stable and correct | Stable and wrong |
|---|---:|---:|---:|---:|
| Full telemetry | 100% | 355 | 284 | 1 |
| Manyworlds exact archive | 20.05% | 355 | 284 | 1 |
| Manyworlds, strict 20% cap | 19.22% | 348 | 283 | 1 |
| UniSage adapter, 20% cap | 19.18% | 274 | 165 | 9 |
| Error-first tail, 20% cap | 19.24% | 280 | 149 | 3 |
| Uniform, 20% cap | 19.13% | 230 | 51 | 7 |
| Head, 20% probability | 20.29% | 236 | 49 | 9 |

**Stable errors count as failures.** Replay [the stable error](https://nazeeh111.github.io/Manyworlds/#test-0202). On incident 0202 the model consistently blamed quote when the fault was in charge.

The exact archive preserved every winning label through two deletions and used **8,005,263 of 39,918,537 bytes**. Its per-incident size varies. A hard cap gives up that guarantee. Both window policies inspect the full incident before choosing what to store. [The full comparison](docs/results.md) includes the tested native [OpenTelemetry rule](otel/README.md), UniSage adaptations, timing boundaries and negative results.

## How the search works

1. **Learn votes that can be reused.** A shared neural network reads service context within one trace. Three trained networks compile to [one integer table](weights/joint.json). The strongest seven votes per service decide its score.
2. **Train for a cheap first proof.** Reward the true service for staying ahead after losing its strongest observations. Joint training reduced fallback search from 16 incidents to 4 against equal-rank accuracy-only training. It also got two fewer diagnoses right.
3. **Join equivalent paths.** The [general auditor](manyworlds/audit.py) merges deletion paths with identical future options. For pairs, [four interaction groups](manyworlds/pairs.py) suffice. The [checker](checker.py) uses a different threshold optimization.
4. **Keep the backup evidence.** Retain the traces needed by every service still capable of winning. [The retention theorem](docs/verification.md#a-lossless-retention-theorem) explains why any allowed removal produces the same diagnosis in the exact archive.

On encoded full windows, the bounded group kernel took a median **2.66 µs**, compared with **16.98 µs** for an optimized batch and **2.71 µs** for early exit given the same bound. These timings exclude ingestion and proof serialization. Selection increased median collection-plus-replay cost for a single pass. [Research and alternatives](docs/research.md) · [Explore the measurements](https://nazeeh111.github.io/Manyworlds/#results) · [Evidence index](results/README.md)

## Scope

This model predicts one of six services. It cannot diagnose an unseen topology without adaptation. The certificate verifies a model answer under missing evidence. It does not establish a physical cause. On a separate [90-case RCAEval metrics probe](docs/results.md#transfer-to-rcaeval), a simple peak-change rule outscored the transferred model, 73 to 71 across eleven candidates.

[Data and provenance](data/README.md) · [Floating parameters](weights/networks.json.gz) · [Reproduction guide](docs/reproduce.md) · [Report an issue](https://github.com/nazeeh111/Manyworlds/issues)

Original code, trained weights and Relay captures use the [MIT license](LICENSE). [RCAEval data](data/RCALICENSE) and [Public Sans](web/assets/OFL.txt) retain their own notices. The [UniSage comparison](experiments/unisage.py) obtains pinned upstream modules separately.
