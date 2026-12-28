# Manyworlds 3 results

**The model can be exactly reproducible and still be wrong.** On the main replication the selected model got 682 of 768 incidents right. Of 477 stable answers, 473 were correct. All four stable mistakes count as failures. A simple timing rule got 692 right and a second independent comparison also favored that rule.

[Interactive replay](https://nazeeh111.github.io/Manyworlds/v3.html) · [Research report](../output/pdf/Manyworlds-3.pdf) · [All weights and data](../v3/) · [Reproduction](reproduce-v3.md) · [Proof and algorithms](all-subsets.md) · [Literature](research-v3.md)

## One pair changes the diagnosis, one more loss restores it

The [replication example](../v3/paired/example/) is the first correct case with no reversing singleton and exactly one reversing pair. Eight incidents qualified. The programmed fault was a retry at catalog under masked signals. Positions here start at one.

| Removed | Catalog score | Charge score | Winner |
|---|---:|---:|---|
| Nothing | 100 | 55 | catalog |
| 18 | 76 | 55 | catalog |
| 22 | 75 | 55 | catalog |
| 18 and 22 | 51 | 55 | **charge** |
| 11, 18 and 22 | 51 | 37 | **catalog** |

[Replay 0027](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0027) · [1,177 score rows](../v3/paired/example/scores.csv) · [Minimum proof](../v3/paired/example/proof.json) · [Raw traces](../v3/paired/example/otlp/traces.jsonl) · [Linked logs](../v3/paired/example/otlp/logs.jsonl)

Deleting 15 instead of 11 also restores catalog. All other single additions to that pair still favor charge. Thus a certificate through a budget must cover **every smaller deletion size**. Checking just the outer boundary can be misleading. In the first study's [case 0469](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/first/0469) the unique pair is 43 and 44. Each alone lowers quote from 149 to 118. Both together leave quote and dispatch tied at 87. The public service order selects dispatch.

## Three public commitments

Every row below describes a different prospective question. All data have since become public regression material. Each commitment fixed the algorithm, measurement rules, weights and workload plans before its new test requests. We checked the public GitHub readback before collection. This is time ordering in a project repository. There is no third-party custody or secret generator.

| Question | Commitment and protocol | First request, UTC on 28 Dec 2026 | Released input |
|---|---|---|---|
| Does deleting evidence predict repair? | [02:39:02 readback](https://github.com/nazeeh111/Manyworlds/commit/2fa143a1af629c13e054a755367ab53431933c55) · [plan](plan-v3.md) | 02:39:22 | [768 plans × 3 arms](https://github.com/nazeeh111/Manyworlds/commit/42fb26aaad705bb1827659bf6733092d94399b16) |
| Can matched training help on new incidents? | [08:08:04 readback](https://github.com/nazeeh111/Manyworlds/commit/95c4ad6180b3e6c026513ace45fbe74ff0875b05) · [plan](paired-plan.md) · [outages](group-plan.md) | 08:08:18 | [768 injections and 192 controls](https://github.com/nazeeh111/Manyworlds/commit/be85ea345c58b0497d8f8dae390c6d0b984342c8) |
| Does charging for exact state visits help? | [12:59:08 readback](https://github.com/nazeeh111/Manyworlds/commit/dec6748b5c0bddc4690d854f293d396212b9c510) · [plan](economy-plan.md) | 12:59:49 | [600 injections](https://github.com/nazeeh111/Manyworlds/commit/2154196a72723f679bcff061dd873868ec77885c) |

The clock entries record the capture start in each local manifest. The [worker program](../experiments/capture.py) executes six long-lived Python processes under an IPC gateway. Requests exercise inventory queries, compression, charge calculations, retries, rejection, timing delays and database scans. Each window contains 48 whole request traces with their linked logs. The study checks actual captured times and statuses, including naturally occurring variation. The injected faults, scheduling and route mixtures are programmed. These workloads are neither production traces nor samples from a customer population.

The 3,864 distinct study windows contain 185,472 new traces. The unit of diagnostic comparison is a workload plan. The three arms share one plan. We never use individual masks as independent observations. Nominal intervals are Wilson intervals for rates or paired normal intervals over window differences. Related workloads, a shared host, exploratory analyses and multiple comparisons limit inferential claims. No numerical result justifies a production reliability guarantee.

## First study · a deletion is a poor proxy for a repair

The initial development contest included eight three-seed fits from scratch and three three-seed residual fits. The selection rule chose a simpler six-bit conversion of the already trained v2 model, with a new restriction to one positive owner per trace. The first study [reports](../v3/results/summary.json) 617/768 correct (80.34%), 410 stable and correct, 39 stable failures. V2 got 637 right on the same incidents. The conversion won five and lost 25, a difference of −2.60 percentage points with nominal 95% interval −3.99 to −1.22. No unsupported original was counted as successful. The conversion permitted fully factorized counting. V2 exceeded the shared-observation limit on one all-size query, while its original prediction still counted.

For each request the [matched generator](../round3/capture.py) shuffled three executions. The original had a primary injection. The repeat used the same program. The repair switched off only the primary fault, leaving the job and other disturbances in place. We also deleted all directly affected traces from the original observations without running the workers again.

| Contrast with the original | Changed answer | Share |
|---|---:|---:|
| Repeat unchanged | 77 | 10.03% |
| Remove the affected observations | 522 | 67.97% |
| Switch off the primary intervention | 550 | 71.61% |

The paired change difference between repair and repeat was 61.59 points, with interval 57.55 to 65.62. **Deleting the observations disagreed with switching off the fault in 184 of 768 cases.** In 70, the tests disagreed on whether a change occurred at all. Only 200 of 319 reported minimum witnesses touched a primary-affected trace. A different minimum witness could touch different traces.

There were 4,248 affected calls. Gateway errors on these calls fell from 1,156 to 149 after the intervention and stayed at 1,156 on repeat. The median per-plan fall in worker time per affected call was 697 microseconds. Of the 192 repairs with a smaller secondary intervention remaining, the classifier identified that service in 82. These outcomes concern the actual local programs.

For the original incidents, the index used 738,194 of 78,493,327 JSON bytes. The 20% pivotal archive retained 73.92% of affected raw traces. Its raw-only capped rival also got 617 right but changed 8,518 masked answers and increased stable failures to 62. [All 30 policies](../v3/results/policies.csv) · [Per-plan outcomes](../v3/results/interventions.jsonl.gz)

## Replication · diagnosis and withheld calls

After the first trial was public, the fitting set expanded to 960 triplets including calibration. We kept every arm of a plan together. Training used 767 plans and development used 193. The winning model adds a supervised intervention contrast and repeat-variation penalty. It averages three small neural networks and exports all 4,609 finite input cells into an integer table. The deployed model never sees arm labels, the ground truth, the assignment mask or the other executions at inference. [Training code](../paired/learn.py) · [Development contest](../v3/paired/weights/selection.json) · [Frozen weights](../v3/paired/weights/deployed.json)

| Model on the same 768 injections | Right | Stable right | Stable wrong | Selected wins / losses against it |
|---|---:|---:|---:|---:|
| Selected matched model | **682** | 473 | 4 | — |
| Incident only | 681 | 471 | 3 | 7 / 6 |
| Repeat without repair | 684 | 476 | 3 | 3 / 5 |
| Matched with extra margin | 684 | 475 | 3 | 3 / 5 |
| Clock-calibrated timing rule | **692** | 477 | 2 | 12 / 22 |
| First deployment | 676 | 474 | 3 | 27 / 21 |
| V2 | 685 | 491 | 4 | 27 / 30 |

The selected deployment got **88.80%** right, nominal interval 86.38–90.84%. Compared with v2 the difference was −0.39 points, interval −2.32 to +1.54. Compared with the matched repeat-only fit the difference was −0.26 points, interval −0.98 to +0.46. Against the simple rule the difference was −1.30 points, interval −2.79 to +0.18. This run provides no evidence for an accuracy gain from the additional loss. The [full table](../v3/paired/results/summary.json) includes all 12 candidates. The timing rule has no learned neural residual but does use the calibrated duration offsets from earlier observations.

| Condition | Cases | Matched right | Stable right | Stable failures | Timing rule right | V2 right |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary | 192 | 188 | 162 | 0 | 191 | 188 |
| Shifted | 192 | 175 | 124 | 0 | 175 | 174 |
| Overlapping faults | 192 | 157 | 87 | 1 | 162 | 163 |
| Masked signals | 192 | 162 | 100 | 3 | 164 | 160 |

There were 166 original predictions changed by one deletion and 125 requiring two. The other 477 were stable through two. No injected original lacked support. The four stable failures were [0063](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0063) catalog miscalled as dispatch, [0459](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0459) stock as catalog, [0587](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0587) basket as dispatch and [0660](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0660) dispatch as catalog. Their minimum depth was three in every case. These four mistakes receive zero credit.

### The model has no healthy class

The 192 additional control windows had no programmed primary or secondary fault. Random background disturbance continued. Half also had signals masked. Each gate is a separate empirical decision on whether to issue a diagnosis. Withheld calls earn zero diagnostic credit. The deletion proof is about the ungated classifier.

| Gate | Calls on 768 | Correct calls | Stable errors among calls | False calls on 192 controls |
|---|---:|---:|---:|---:|
| Always when supported | 768 | 682 | 4 | 192 |
| Stable through two | 477 | 473 | 4 | 13 |
| Peak score | 500 | 485 | 3 | 4 |
| Lead over next service | 424 | 422 | 2 | 7 |
| Survival at 24 deletions | 342 | 342 | 0 | 8 |
| Local features | 548 | 532 | 3 | 9 |
| Local plus deletion counts | 546 | 531 | 3 | 8 |

The last gate achieved 97.25% correct among calls, with a nominal 95% interval of 95.52–98.33%, but withheld 222 incidents. Its 8/192 false call rate has interval 2.13–8.01%. The survival gate's observed 342/342 on accepted injections is a result on this set with limited coverage. It still raised alarms on controls. No gate carries a calibration guarantee on subsequent workloads.

## Retention · identical accuracy can hide missing evidence

All rows below use the **same paired diagnosis model**. The main protocol charges complete UTF-8 JSON body bytes for raw observations and every binary file byte for an archive, including trace IDs, vote records, hashes and optional full records. It excludes shared weights, network framing and database overhead. A retained raw trace includes linked logs. A vote by itself is not available to another diagnostic tool. Raw recall is the percentage of 4,158 primary-affected traces retained in full. Changed labels count disagreements with the full model on 903,936 masks, using the original 48 positions even after retention.

| Method | Charged bytes | Right | Stable right | Stable wrong | Changed labels | Raw recall | Verify µs |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full | 78,594,628 | 682 | 473 | 4 | 0 | 100% | 0.898 |
| Head, 20% probability | 15,403,691 | 384 | 51 | 2 | 454,489 | 19.58% | 0.225 |
| Original Collector rule | 15,423,445 | 525 | 342 | 10 | 244,457 | 69.12% | 0.234 |
| Uniform, 20% | 15,070,670 | 404 | 48 | 3 | 425,933 | 18.33% | 0.225 |
| Error first, 20% | 15,102,511 | 465 | 229 | 10 | 310,325 | 49.23% | 0.238 |
| UniSage order, 20% | 15,092,629 | 528 | 242 | 13 | 258,221 | 50.14% | 0.250 |
| Raw optimized through two, uncapped | 8,676,910 | 682 | 473 | 4 | 0 | 65.30% | 0.164 |
| Raw capped at 20% | 15,109,649 | 682 | 481 | 7 | 840 | 78.43% | 0.254 |
| Index alone | 727,572 | 682 | 473 | 4 | 0 | 0% | 0.902 |
| Index plus strength, 20% | 15,399,673 | 682 | 473 | 4 | 0 | 65.01% | 0.906 |
| Index plus pivotality, 20% | **15,340,061** | **682** | **473** | **4** | **0** | **77.47%** | **0.905** |

Verification is median CPU time to compute minimum depth through two on the encoded dense input. It is faster on many raw policies because they leave fewer observations. The index preserves all 48 positions. Portable readback and other costs appear below. [All 17 policy results](../v3/paired/results/policies.csv) · [Per-incident selections](../v3/paired/results/retention.jsonl.gz) · [Fresh raw checks](../v3/paired/results/replay.jsonl.gz)

The index stores two vote bytes for an active trace plus ID and structural metadata. It represents **0.926%** of the JSON cost but retains zero raw traces. The mixed policy first reserves the index. It then maximizes summed individual pivotality under the remaining charge. Pivotality here is the probability that adding a trace changes the label in a uniformly random arrival order. The objective optimizes that precise quantity. It cannot predict which trace a human will need. The knapsack completed on every replication case.

Removing the index from the 20% pivotal archive leaves 680 correct, five stable mistakes and 7,005 disagreements. The raw-only capped optimizer got the same top-one count as full telemetry yet introduced three new stable failures and 840 disagreements. The supplementary replay re-opened all 13,056 policy outputs, re-inferred on 1,251,750 distinct local raw masks counted across policies and windows, and lifted them to original positions. [Implementation](../paired/replay.py)

The [UniSage adapter](../experiments/unisage.py) runs the [pinned upstream trace and log algorithms](https://github.com/zhouruixingzhu/UniSage_Sampling/tree/0175dc55bb77606204b09dc751035765b81976eb) on completed windows with a fixed earlier reference. It uses upstream ranking, fixed templates, a documented two-minute rate normalization and no metric stream. Empty anomaly rankings triggered the edge-case order in 183 windows. We pack whole traces within the same per-window budget. This tests retention for a common downstream model. It does not replicate the original benchmark or evaluate the full standalone UniSage system. Against this adapter the 20% mixed policy gained 179 diagnoses and lost 25, a paired difference of 20.05 points with nominal interval 16.69–23.41.

## Storage on a compressed pipeline

These are **exploratory** reruns. The Collector emitted real protobuf for every trace and log signal in the replication. IDs were checked after encoding. The [wire report](../v3/paired/results/wire.csv) strips the file exporter's outer length, then batches protobuf by window and signal. It counts each compressed request body with gzip level six. The 768 full windows cost 31,716,679 protobuf bytes, or **6,511,379 compressed bytes**. The original JSON-budget pivotal choice used 34.56% on this basis. Each choice violated a nominal 20% gzip ceiling. A JSON quota does not set a compressed-storage quota.

We then optimized for the measured file sizes by adding records greedily in the specified order, checking the new compressed cost before accepting each record. For raw methods the file charge is the two gzip protobuf bodies. For the model-specific methods it is the compressed binary archive including optional original JSON records. The latter intentionally avoid dependence on protobuf for the reader. The column *complete* counts writes that fit the cap.

| Policy | Cap | Complete | Bytes | Right | Stable wrong | Changes | Raw recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Uniform raw | 20% | 768 | 1,254,879 | 348 | 1 | 483,406 | 13.08% |
| Error first raw | 20% | 768 | 1,253,823 | 374 | 15 | 428,637 | 35.14% |
| UniSage raw | 20% | 768 | 1,254,849 | 451 | 11 | 346,963 | 37.04% |
| Pivotal raw | 20% | 768 | 1,252,547 | 654 | 13 | 43,681 | 64.05% |
| Index with all IDs | 20% | 768 | 1,229,522 | 682 | 4 | 0 | 9.76% |
| Index with sparse IDs | 20% | 768 | 1,257,051 | 682 | 4 | 0 | 48.85% |
| Index with all IDs | 10% | 0 | unresolved | 0 | — | — | 0% |
| Index with sparse IDs | 10% | 768 | 433,932 | 682 | 4 | 0 | 2.21% |

The [all-ID implementation](../v3/paired/results/compressed.json) could not fit its initial index at 10%. All 768 writes were unresolved. No discarded incident receives credit and no impossibility theorem is implied. We added a [sparse format](../v3/paired/results/sparse.json) after observing that failure. It keeps every position, every active ID and all raw records actually selected. It omits IDs for inactive positions without raw bodies. The independent checker re-encodes every ballot from the original. All subset scores remain available by position. Full trace ID membership is lost. At 10% it retained 10,128 of 36,864 original IDs and 252 full raw traces, only 92 of the affected traces. At 20% it retained 10,131 IDs and 3,685 full raw traces. This distinction matters for debugging.

A separate [Collector rule](../v3/otel/README.md) compiled from the zero region of the deployed table retained 4,152 of 4,158 affected traces with no ceiling at 34.95% of compressed bytes. The span filter missed 38 positive ballots across the 960 windows. A join against linked logs restored them. All bytes and the original per-signal body contracts are documented. No conclusion is claimed for other encodings, providers or streaming behavior.

## Independent verification and inference cost

One mask is a set of positions to delete. The independent C++ traversal rereads the raw span and log fields for all surviving observations. For each mask it computes all six scores again. For the opposite check it keeps only those positions. There are 1,177 masks in each direction, including the empty set. All scores must match with zero tolerance. The replication covers **46,080 single deletions and 1,082,880 pairs**, plus 960 undeleted points. It uses the complete set including controls. The timeline and denominators were fixed before collection.

| Test | Model-window evaluations | Fresh integer score comparisons, both directions | Differences |
|---|---:|---:|---:|
| Three executions per plan | 2,304 | 32,541,696 | 0 |
| Replication and controls | 960 | 13,559,040 | 0 |
| Cost study, four models on 600 inputs | 2,400 | 33,897,600 | 0 |
| Total | 5,664 | **79,998,336** | **0** |

This table counts values checked. Each individual 48-trace incident has **281,474,976,710,656** possible subsets. The model counts those algebraically in seven outcome rows and 49 columns. It does not execute that many inferences. [The theorem](../formal/TwoSurvivors.lean) explains why matching every one- and two-survivor score suffices to preserve all subset scores under the stated architecture. [The minimum proof](../formal/Minimum.lean) establishes a lower bound for each rival channel. Neither verifies the end-to-end system or physical cause.

The [original checker](../check_v3.py) completed 2,215 first-study windows and returned unresolved on 89 because of its work bound. These results remain visible. The [independent prefix enumeration](../check_counts.py) agreed on all 2,304. That second method was frozen in advance for the replication and the cost study. It completed both. [Amendment](v3-amendment.md) · [First receipts](../v3/results/extended.jsonl.gz) · [Replication receipts](../v3/paired/results/diagnosis.jsonl.gz) · [Cost-study receipts](../v3/economy/results/checks.jsonl.gz)

The [SMT formulation](../round3/solver.py) checked all model targets and whether a cheaper witness exists. Across the first and second studies Z3 returned 22,848 unsatisfiable results and 18,680 satisfiable results, all expected. These counts refer to solver queries. The first study treats this check as supplementary.

| Full-stream method | First study median µs | Replication median µs |
|---|---:|---:|
| Optimized dense batch | 9.550 | 9.102 |
| Support batch | 2.318 | 2.051 |
| Bounded batch | 1.736 | 1.589 |
| Bounded branch | 1.747 | 1.598 |
| Direct, same dense input | **1.019** | **0.898** |
| Direct, packed input | 0.194 | 0.165 |

All six [timed kernels](../round3/timing.py) answer the same minimum-depth question through two. The last starts with a different memory layout. Native code receives encoded votes. The measured values include preparation of the internal search plan and use randomized balanced order, warmup and 24 calls per cell. The more expensive proof-generating and checking paths have different outputs.

The all-size native kernel took a median 7.45 µs across all 960 windows, versus 334.77 µs in Python. All 329,280 integer entries matched. The reverse pivotality sweep took 1.11 ms versus 4.01 ms for reevaluation and matched every one of 2,211,840 influence coefficients. The primary benchmark keeps the original selector. A separate crossover check compared the 20% archive bytes produced by the faster calculation.

On 768 incident windows portable full decode plus diagnosis and audit took 6.67 ms median thread CPU, versus 0.44 ms from the votes-only index and 1.55 ms from the 20% mixed archive. Selecting the latter took a separate 15.47 ms median with the original selector. The independent prefix checker took 8.97 ms median. Setup, worker execution, transport, storage I/O, other CPU threads and queueing time are outside these measurements. Load on the shared arm64 Mac varied. These are not service throughput numbers.

## Loss dependence changes risk

The [precommitted group study](group-plan.md) equalized the individual loss rate at 19%. Each observation belonged to one of six routes and one of twelve consecutive batches. Failing both groups removes the observation only once.

| Loss law | Mean reversal probability | Mean probability of correct service | No evidence |
|---|---:|---:|---:|
| Independent traces | 9.4641% | 84.9130% | 0.0002% |
| Independent routes | 11.0354% | 82.1765% | 0.0784% |
| Independent batches | 9.9617% | 84.1220% | 0.0050% |
| Routes and batches at 10% each | 10.4808% | 83.1873% | 0.0229% |

A separate native program tried all **251,658,240** overlapping cause assignments on all 960 windows. Every diagram output matched. Among the 768 injected cases, 80 of 477 diagnoses stable through two individual losses could be overturned by a single group failure. Combined grouping raised reversal risk on 581 windows and lowered it on 184, with three equal. [Incident 0389](https://nazeeh111.github.io/Manyworlds/v3.html#outages/paired/0389) is selected for the largest absolute effect. The median graph had 163.5 nodes and the maximum 1,024. Median compilation plus counting and path extraction took 8.48 ms. Brute enumeration plus checking cost 46.11 ms. The canonical group maps cost an additional 469,262 bytes across the injected cases.

The exploratory [exact dependence study](dependence.md) went further. Every individual loss rate and the complete histogram of how many observations disappear now match independent 19% losses. Only the identities of jointly missing traces change. Averaging the exact per-incident minimum and maximum reversal probabilities gave **0.47% and 32.40%**, with independent loss at **9.46%**. For the stable cases alone, the average independent loss risk was 0.92% and the mean maximum 24.90%. The windows may use different extremizing distributions. The result is a sensitivity range, not a forecast.

[All 960 mixtures and price bounds](../v3/paired/results/dependence.jsonl.gz) passed the [separate checker](../check_dependence.py), with at most 69 mixture components and 391 pivots per endpoint. Median solve time was 105.87 ms and check time 16.14 ms. The general [Lean proof](../formal/Dependence.lean) covers why an attainable law that meets the pointwise bound certifies an extremum. The tool validates the hypotheses on a particular input.

## Direct training against verification cost

After both earlier cohorts were public, we fit two matched integer tables from 1,152 incidents and selected among three starts on another 384. The cost term counts partial channel states **and** distinct service scores, both exactly, by bitsets. Both arms reward correct diagnoses and penalize stable errors. The only difference in the search objective is the state price. [Protocol](economy-plan.md) · [Search history](../v3/economy/weights/search.json) · [Full results](../v3/economy/results/summary.json)

| Frozen candidate on 600 fresh inputs | Correct | Stable right | Stable wrong | States | All-size median µs |
|---|---:|---:|---:|---:|---:|
| Priced states | 519 | 377 | 6 | 24,620 | 5.721 |
| Zero state price | 527 | 379 | 6 | 26,458 | 6.109 |
| Timing and alarm rule | **533** | 371 | 3 | 38,492 | 8.287 |
| Replication model | 525 | 368 | 3 | 53,406 | 9.953 |

Directly charging for states saved 1,838 visits (6.95%) at the cost of eight correct diagnoses. The priced model gained zero and lost eight, a difference of −1.33 points with nominal interval −2.25 to −0.41. Four of the losses occurred among the 120 weak interventions. A smaller verifier can be a worse diagnostic model. The [timing rule](../v3/paired/weights/timing-rule.json) had the highest observed accuracy again, while the zero-price fit had the most stable correct outcomes. These observations do not change the default deployment or the earlier reported accuracy.

## Transfer and limitations

The retrospective [external run](../v3/results/external.json) reused the [existing input mapping](transfer-v2.md) on 49 later public Nezha episodes. The **first conversion** got 32 right, including 30 stable and correct. Four stable mistakes and one unsupported prediction received no credit. A second, explicit integer counter matched all 187,989 coefficients through 555 traces. This tests arithmetic beyond Relay and illustrates a transfer gap. It is not blind evidence for the paired model, a production detection rate, or an OTLP byte comparison.

The strongest claims of this release are about **the behavior of a fixed classifier on specified evidence**. The trained table is small, tied to calibrated service names and unable to represent arbitrary cross-trace interactions. The published bound covers whole-trace loss with linked logs. Missing individual fields, changing the clock thresholds or model, drift, attack and interventions on the physical system require separate evidence.
