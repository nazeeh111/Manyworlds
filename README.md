# Manyworlds

**Which missing traces would change a diagnosis?** Manyworlds is an open-weight service classifier. It finds a smallest set of traces whose removal changes the answer, certifies stability through a requested deletion budget, or returns unresolved.

[**Replay the incident**](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0027) · [Download v3](https://github.com/nazeeh111/Manyworlds/releases/tag/v3.0.0) · [12-page report](output/pdf/Manyworlds-3.pdf) · [Weights and data](v3/) · [Reproduce](docs/reproduce-v3.md)

[![The catalog diagnosis survives all single deletions. Only losing traces 18 and 22 together moves charge ahead. Losing 11 as well restores catalog.](docs/reversal-v3.svg)](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0027)

In [incident 0027](v3/paired/example/), **all 48 single deletions are safe**. One pair out of 1,128 reverses the answer. Drop trace 11 as well and catalog wins again. The model gets the original service right. Whether a change to the evidence predicts a physical repair is a separate experiment.

## Run it locally

The demo, auditor and independent checkers run with Python 3.12+ and the standard library. The [single Python download](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v3.0.0/Manyworlds.pyz) embeds the trained model and the example.

~~~sh
python3 -BS Manyworlds.pyz demo
~~~

From a checkout or the [small audit kit](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v3.0.0/Manyworlds-audit-v3.0.0.zip), run

~~~sh
x=v3/paired/example
python3 -BS -m manyworlds.v3 demo
python3 -BS -m manyworlds.v3 audit "$x/incident.json" --budget 2
python3 -BS -m manyworlds.v3 predict "$x/index.mw" --archive --drop 18 22
python3 -BS check_counts.py v3/paired/weights/deployed.json \
  "$x/incident.json" "$x/proof.json" --budget 2 --counts "$x/counts.json"
~~~

[Command guide](v3/kit.md) · [OpenTelemetry Collector rule](v3/otel/) · [All 1,177 score rows](v3/paired/example/scores.csv) · [Independent checker](check_counts.py)

## What the experiments found

| Question | Result |
|---|---|
| Does losing evidence look like fixing a service? | [Deleting the affected traces](https://nazeeh111.github.io/Manyworlds/v3.html#repair/first) disagreed with running the same requests with the fault switched off in **184 of 768** plans. |
| Can stable answers be wrong? | The trained model diagnosed **682/768** new injections correctly. Among 477 diagnoses stable through any two losses, 473 were correct and [four were wrong](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0063). All four counted as failures. |
| What can disappear together? | A [single route or batch outage](https://nazeeh111.github.io/Manyworlds/v3.html#outages/paired/0389) could overturn **80 of 477** diagnoses stable through two individual losses. Every one of 251,658,240 overlapping failure combinations was independently checked. |
| Can a model keep all its answers in fewer bytes? | An ID-and-vote index preserved every subset score in **0.926%** of the uncompressed JSON body bytes. It preserved **no raw traces**. At a 20% JSON ceiling the mixed archive also retained 77.47% of the affected raw traces. |
| Does training for cheaper verification work? | On [600 more incidents](docs/economy-plan.md), charging for actual verification states saved **6.95%** of visits and lost **eight** correct calls. A [simple timing rule](v3/paired/weights/timing-rule.json) was more accurate than the neural deployment on both later tests. |

The three test cohorts were committed before collection and executed on a six-worker local store. The trained deployment has a fixed service roster and no healthy class. No claim of production accuracy follows. [Read all results, including failures](docs/results-v3.md)

## What survives a storage limit?

The original comparison uses 768 new incidents. All sampling methods feed the same classifier. The hard ceiling is 20% of each window's uncompressed OTLP JSON request bodies. A changed answer is a disagreement with full telemetry across 903,936 original, single and pair deletion masks. Verification times are median thread CPU on dense encoded input, excluding collection and selection.

| Retention | Bytes kept | Right | Stable wrong | Changed answers | Verify µs |
|---|---:|---:|---:|---:|---:|
| Full telemetry | 100% | 682 | 4 | 0 | 0.898 |
| Uniform | 19.18% | 404 | 3 | 425,933 | 0.225 |
| Error first | 19.22% | 465 | 10 | 310,325 | 0.238 |
| UniSage ordering | 19.20% | 528 | 13 | 258,221 | 0.250 |
| Optimized raw | 19.22% | 682 | 7 | 840 | 0.254 |
| Index plus pivotal traces | 19.52% | 682 | 4 | 0 | 0.905 |

The same full-input query took 1.589 µs with optimized bounded batching. A direct check costs less than computing the entire outcome distribution. The native all-size counter took a median 7.45 µs across 960 windows.

**Check the denominator.** The mixed selection above used 34.56% against already compressed protobuf. At a hard 20% compressed limit, a [separate sparse archive](docs/results-v3.md#storage-on-a-compressed-pipeline) preserved all positions and 48.85% of affected raw traces. IDs of omitted zero-vote records were discarded. [Compare budgets](https://nazeeh111.github.io/Manyworlds/v3.html#results/paired)

## How it works

Each trace and its linked logs produce at most one vote. The scorer combines the strongest five votes per channel. A deletion can affect only its owner's channel. Partial calculations that have filled the same number of slots with the same score share every later computation. Counting their multiplicities gives a distribution over **all 281,474,976,710,656 subsets** of 48 traces without running that many inferences.

Matching all one- and two-survivor scores proves equality of all larger subset scores for this architecture. A separate minimum-deletion algorithm constructs a shortest path to every reachable service. A third solver finds the [sharpest possible risk range](docs/dependence.md) when each trace's probability of disappearing and the complete loss-count histogram are fixed. It supplies distributions that attain the bounds and prices that certify them.

[Mathematics](docs/all-subsets.md) · [Three Lean proofs](formal/) · [Research and design choices](docs/research-v3.md) · [Release checks](reviews/v3-release.md) · [Version 2](https://github.com/nazeeh111/Manyworlds/tree/v2.0.0) · [Original release](https://github.com/nazeeh111/Manyworlds/tree/v1.0.0)
