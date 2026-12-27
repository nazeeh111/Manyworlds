# Manyworlds

**How much telemetry has to disappear before the diagnosis changes?**

Manyworlds is an open-weight diagnostic model for trace windows. It names a service, then finds a smallest set of observations that changes its answer, certifies stability through a deletion budget, or explicitly returns unresolved. Each observation is one complete trace and the logs it links to.

## One pair reverses the diagnosis

In [incident 0017](examples/README.md), **every one of the 48 single deletions leaves charge in front**. Exactly one of 1,128 pairs flips the answer to stock.

| Traces removed | Charge score | Stock score | Winner |
|---|---:|---:|---|
| None | 1,296 | 434 | charge |
| 9 | 850 | 434 | charge |
| 10 | 864 | 434 | charge |
| Both | 418 | 434 | stock |

The [score table](examples/worlds.csv) contains fresh inference on every surviving set. The [six-trace archive](examples/retained.json) preserves all those winning labels. The full incident occupied 104,669 OTLP body bytes. Its archive occupied 13,088 bytes.

[The pre-collection commit](https://github.com/nazeeh111/Manyworlds/commit/6096d45c16eb06ff08a998062d37e101f578fa43) pins the [plan](docs/plan.md), [weights](weights/joint.json) and [retention rule](otel/rule.json). The [later run](results/data.json) collected 384 incidents on a local fault-injection workload. The aggregate comparison is in progress at this revision.

## Try it

From this directory, use Python 3.12. The deployed model, auditor and standalone checker use the standard library.

```sh
python3 -m manyworlds audit examples/incident.json --budget 2
python3 checker.py weights/joint.json examples/incident.json examples/flip.json --budget 2
python3 -m experiments.freeze
```

The checker verifies that no smaller deletion can flip the model and checks the witness against freshly encoded telemetry. [Read the proof](docs/verification.md) for the exact scope. A stable wrong answer is a diagnostic failure.

## What is here

* The [auditor](manyworlds/audit.py) merges paths with the same remaining decisions. The [checker](checker.py) independently optimizes the opposing margin using a threshold identity.
* [Training](experiments/train.py) combines classification loss with pressure to close the auditor's cheap bound. The deployed weights are the complete integer lookup table of the finite feature domain.
* [OpenTelemetry rules](otel/collector.yaml) use error status and service-specific duration thresholds. The [window policy](manyworlds/retention.py) can also preserve every diagnosis through the stated budget.
* The [workload](experiments/capture.py) runs six local service processes and a gateway. The trace and log timings are measured under fault injection. This benchmark does not establish effectiveness on a production fleet.

Original code, generated telemetry and trained weights are released under the [MIT license](LICENSE). The [UniSage adapter](experiments/unisage.py) fetches independently pinned upstream files when requested. Those files are excluded from this repository and retain their upstream terms.
