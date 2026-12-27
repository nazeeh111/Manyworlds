# Manyworlds

**How much telemetry has to disappear before the diagnosis changes?**

Manyworlds is an open-weight diagnostic model for trace windows. It names a service, then finds a smallest set of observations that changes its answer, certifies stability through a deletion budget, or explicitly returns unresolved. Each observation is one complete trace and the logs it links to.

## Pre-collection record

This revision fixes the [evaluation plan](docs/plan.md), [trained model](weights/joint.json), [retention policy](otel/rule.json) and [content digests](data/freeze.json) before the later fault injection run. The [development results](weights/development.json) concern model selection. Held-out performance has yet to be measured at this revision.

## Try it

From this directory, use Python 3.12. The deployed model, auditor and standalone checker use the standard library.

```sh
python3 -c 'from experiments.io import stream,write; write("incident.json",next(stream("data","dev"))[1])'
python3 -m manyworlds audit incident.json --budget 2 --out proof.json
python3 checker.py weights/joint.json incident.json proof.json --budget 2
python3 -m experiments.freeze --before-test
```

The first development incident predicts stock and is stable through two observations. [Read the plan](docs/plan.md) for the scope of this certificate. A stable wrong answer is a diagnostic failure.

## What is here

* The [auditor](manyworlds/audit.py) merges paths with the same remaining decisions. The [checker](checker.py) independently optimizes the opposing margin using a threshold identity.
* [Training](experiments/train.py) combines classification loss with pressure to close the auditor's cheap bound. The deployed weights are the complete integer lookup table of the finite feature domain.
* [OpenTelemetry rules](otel/collector.yaml) use error status and service-specific duration thresholds. The [window policy](manyworlds/retention.py) can also preserve every diagnosis through the stated budget.
* The [workload](experiments/capture.py) runs six local service processes and a gateway. The trace and log timings are measured under fault injection. This benchmark does not establish effectiveness on a production fleet.

Original code, generated telemetry and trained weights are released under the [MIT license](LICENSE). The [UniSage adapter](experiments/unisage.py) fetches independently pinned upstream files when requested. Those files are excluded from this repository and retain their upstream terms.
