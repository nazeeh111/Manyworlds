# Manyworlds 2 on 768 later incidents

**705 correct diagnoses, 524 stable and correct, five stable and wrong.** V2 diagnosed 26 more incidents correctly than the previous release on these same inputs. Its minimum archives kept 11.54% of the OTLP body bytes. All 768 minimum byte counts were independently verified.

This experiment used measured fault injections in a six-worker store. The separate [Nezha test](transfer-results.md) shows how much changes on unfamiliar systems. None of these are live production outcomes.

[Interactive comparison](https://nazeeh111.github.io/Manyworlds/#results) · [Protocol](plan-v2.md) · [Evidence](../v2/results/README.md) · [Reproduce](reproduce-v2.md)

## One replayable reversal

In [incident 0200](../v2/examples/README.md), removing trace 9 alone left dispatch at 966 and removing trace 25 alone left it at 980. Stock held at 628. Removing both left dispatch at 591. This was the only reversing pair out of 1,128, and every singleton was safe.

The data contain [three](../v2/results/challenge.json) correctly diagnosed incidents with exactly one reversing pair and no single reversal. The predeclared rule picks the first. For a case where deleting the strongest votes gives a misleading result, see [incident 0019](research-v2.md#why-a-cheap-bound-sometimes-fails).

## What was held out

The public [commitment](https://github.com/nazeeh111/Manyworlds/commit/0a47d14ad4945dc6c6e7588902fce150336c55f4) fixed the primary model, ablations, policies, metric definitions and raw-data challenge before [the later collection](https://github.com/nazeeh111/Manyworlds/commit/78e7dcc97e45b33f9f662f0710b68df838213722). The local freeze was recorded at 13:56 UTC on 27 December 2026. GitHub readback preceded the first later request at 13:59 UTC. The 768 new test windows contain distinct traces, with no crossover from training or development. The generator and the labels are public. This is temporal separation with a published commitment, without third-party custody.

The [input checks](../v2/results/validation.json) reconstructed the programmed interventions and counted 36,864 traces, 171,089 spans and 41,716 linked logs. The independent challenge used **all 768 windows**, with no dependence on correctness, ease of verification or sampling success.

## Diagnosis before retention

The last three columns describe the deployed joint model and its minimum-byte archive. All top-one columns are counts of correct diagnoses.

| Workload | Windows | v1 | Single pool | ERM | Joint | Stable correct | Stable failures | Archive share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary | 288 | 275 | 270 | 285 | 282 | 232 | 0 | 10.49% |
| Shifted | 288 | 248 | 242 | 251 | 250 | 173 | 2 | 11.85% |
| Two faults | 96 | 84 | 82 | 86 | 88 | 66 | 1 | 13.25% |
| Missing signals | 96 | 72 | 74 | 83 | 85 | 53 | 2 | 12.20% |
| All | 768 | 679 | 668 | 705 | 705 | 524 | 5 | 11.54% |

Full-input accuracy was **91.80%**, with a nominal 95% Wilson interval of 89.64–93.54%. Compared with v1, v2 won 47 incidents and lost 21, a paired gain of 3.39 percentage points with a nominal 95% interval of 1.29–5.48. This comparison combines more training data, a different architecture and a different objective.

Ordinary traffic had the highest accuracy. In shifted windows, the route mixture, load and background disturbances changed and a database scan replaced the CPU loop. The overlap stratum added a second, smaller fault. The loss stratum removed worker status fields and log records before the model saw them. We scored against the primary injected service throughout.

### Training for verification

| Model | Correct | Stable correct | Stable failures | Fallback windows | Extra states |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 | 679 | 503 | 5 | 11 | different solver |
| Joint, one pool | 668 | 483 | 4 | 2 | 9 |
| ERM, three channels | 705 | 524 | 4 | 12 | 90 |
| Joint, three channels | 705 | 524 | 5 | 5 | 20 |

Accuracy-only training and joint training got **the same total correct**. Nine episodes favored each. They also tied for the number of stable correct results. Joint training reduced fallback searches from 12 to 5 and additional search states from 90 to 20, at the cost of one more stable error. The gain is in proof work. These observations give no evidence of a diagnostic accuracy gain from the joint objective alone.

The same-rank pooled ablation had fewer searches than either three-channel model but got 37 fewer cases right than the joint model. Counting proof shortcuts without checking the answer would favor the wrong design. The [training curves](../v2/weights/development.json) include every seed and both ranks. The development selection rule was fixed before capture.

### Simple controls

An exploratory [sensitivity check](../v2/results/controls.json) compared the neural classifier with rules using no learned weights. Most-frequent worker got 150 right and the longest worker span got 311. Counting alarms or slow calls above a duration threshold got 679 correct, both with and without separate symptom groups. The grouped rule got 516 stable correct and four stable wrong. The cutoff was the strongest of six bins in a pilot on the original development windows. This comparison was added after the seal. It is descriptive and was not used to reselect a model.

## Verification coverage

* Among the full windows, **125** had a single reversal, **114** required two removals and **529** stayed stable through two. There were no unresolved results at the trial limit. At budget four, another 116 had minimum size three, 110 had minimum size four and 303 stayed stable. The full fresh-inference enumeration applies through two deletions.
* The [fresh C++ reference](../experiments/reference2.cpp) re-encoded 41,619,456 surviving observations over 36,864 singles, 866,304 pairs and 768 original windows. There were zero discrepancies across 5,423,616 service scores. The archive was independently re-encoded for its 14,746 distinct local masks. Intersecting each original mask with its archive preserved all 903,936 winning labels.
* The [portable auditor](../manyworlds/v2/audit.py) closed 529 cases by a bound and 234 by directly replaying a matching attack. Five needed search. An [independent checker](../check_v2.py) reconstructed the scores, safe prefix and witnesses. The [Z3 run](../v2/results/smt.jsonl.gz) returned all 3,314 expected answers, including 768 restoration checks and 768 price lower-bound queries. No query returned unknown. Solver checks supplement the preregistered raw challenge.

### Stable mistakes are failures

| Case | Workload | Injected | Diagnosed |
|---|---|---|---|
| [0390](https://nazeeh111.github.io/Manyworlds/#case/0390) | Shifted | dispatch | quote |
| [0564](https://nazeeh111.github.io/Manyworlds/#case/0564) | Shifted | basket | dispatch |
| [0586](https://nazeeh111.github.io/Manyworlds/#case/0586) | Two faults | charge | dispatch |
| [0698](https://nazeeh111.github.io/Manyworlds/#case/0698) | Missing signals | basket | stock |
| [0736](https://nazeeh111.github.io/Manyworlds/#case/0736) | Missing signals | charge | quote |

These five cases receive zero credit, as do all unsupported or empty guesses. The stable-and-correct fraction was 68.23%, with a nominal 95% Wilson interval of 64.85–71.42%. A certificate proves a fact about this model's response to recorded evidence. It cannot prove which service actually failed.

## Storage and downstream outcomes

The charge is the sum of canonical uncompressed OTLP/HTTP JSON trace and log body lengths. One whole trace and all linked logs are selected or omitted together. No selector sees the assignment manifest. Capped policies choose which observations to retain after inspecting the window. Head sampling uses trace ID alone. The uncapped Collector rule uses training-calibrated per-service thresholds and errors.

Changed labels are disagreements with full evidence across the 903,936 original and deletion states. The denominator is constant because each original deletion is intersected with the retained set. The final column asks a different question, namely what fraction of all calls affected by the primary intervention remained available.

| Policy | Bytes | Share | Top 1 | Stable correct | Stable failures | Changed labels | Injected traces kept |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 79,316,384 | 100.00% | 705 | 524 | 5 | 0 | 100.0% |
| Minimum archive | 9,150,196 | 11.54% | 705 | 524 | 5 | 0 | 66.1% |
| All scores | 29,257,735 | 36.89% | 705 | 524 | 5 | 0 | 92.1% |
| Collector rule | 16,187,809 | 20.41% | 558 | 393 | 9 | 252,554 | 70.8% |
| Head 20% | 15,875,655 | 20.02% | 409 | 88 | 28 | 427,586 | 20.1% |
| Manyworlds 10% | 7,345,314 | 9.26% | 692 | 578 | 24 | 30,906 | 55.3% |
| Error first 10% | 7,348,702 | 9.27% | 361 | 92 | 14 | 493,988 | 20.8% |
| Uniform 10% | 7,256,269 | 9.15% | 280 | 37 | 151 | 556,819 | 8.4% |
| UniSage adapter 10% | 7,330,594 | 9.24% | 396 | 106 | 28 | 430,828 | 19.6% |
| Manyworlds 20% | 15,241,614 | 19.22% | 705 | 534 | 7 | 1,229 | 79.9% |
| Error first 20% | 15,217,570 | 19.19% | 524 | 234 | 8 | 309,975 | 43.1% |
| Uniform 20% | 15,217,883 | 19.19% | 402 | 70 | 32 | 425,862 | 18.6% |
| UniSage adapter 20% | 15,219,026 | 19.19% | 509 | 262 | 11 | 292,433 | 45.3% |
| Manyworlds 30% | 23,134,767 | 29.17% | 705 | 524 | 5 | 0 | 94.1% |
| Error first 30% | 23,164,193 | 29.20% | 594 | 331 | 7 | 201,578 | 61.3% |
| Uniform 30% | 23,174,670 | 29.22% | 475 | 130 | 14 | 338,572 | 28.8% |
| UniSage adapter 30% | 23,144,453 | 29.18% | 573 | 366 | 10 | 192,779 | 66.6% |
| Error first matched | 8,558,933 | 10.79% | 374 | 105 | 9 | 486,205 | 23.8% |
| Uniform matched | 8,517,714 | 10.74% | 279 | 39 | 143 | 562,789 | 9.4% |
| UniSage adapter matched | 8,490,111 | 10.70% | 389 | 93 | 29 | 431,959 | 20.7% |

The **minimum archive** kept 4,084 traces and 9,150,196 of 79,316,384 bytes. Its [contract](restore.md) covers every intermediate restoration, and requires a positive winning score whenever the original world has one. The most expensive window required 28.18% of that incident's bytes. The original archive for v1, run on these same later windows with its own model, consumed 17,092,897 bytes. The models and their decisions differ, so the 46.5% reduction combines model and archive changes.

The price receipts total 1,303,805 additional bytes in canonical JSON. Keeping them increases the total to 10,454,001 bytes, or 13.18% of input. The median receipt occupies 665.5 bytes. The largest occupies 41,088 bytes. Model distribution, transient buffering, capture metadata and verification logs are outside the telemetry measure.

### What the cap changes

A 20% cap had room for the minimum archive in 739 windows. In 23 more it certified one deletion, and in six it certified only the undeleted decision. **All original diagnoses still matched**, but 25 singleton outcomes and 1,204 pair outcomes differed. The fixed cap increased stable errors from five to seven. At 10%, the model had 24 stable errors. Sampling can make a wrong answer look harder to dislodge.

At the same 20% ceiling the Manyworlds selector gained 217 correct diagnoses relative to the UniSage adapter and lost 21. The paired difference was 25.52 percentage points, with a nominal interval of 22.02–29.02. Against error-first tail sampling, the gain was 23.57 points with a nominal interval of 19.99–27.15. The matched rows give other rankers the actual minimum-archive price **for each incident**. Whole-trace packing can underspend that ceiling.

### Which mistakes did retention make stable?

Compare each incident with its own full stream. A **new stable failure** is a wrong or unsupported diagnosis that was not already a stable failure with full evidence. It includes an existing mistake that can no longer be overturned by dropping up to two observations. The last column isolates cases that started out correct. Every failure counts, including zero-score ties.

| Policy | Stable failures | Already stable failures | New stable failures | Correct became stable failures |
| --- | ---: | ---: | ---: | ---: |
| Minimum archive | 5 | 5 | 0 | 0 |
| Manyworlds 10% | 24 | 5 | 19 | 1 |
| Manyworlds 20% | 7 | 5 | 2 | 0 |
| Manyworlds 30% | 5 | 5 | 0 | 0 |
| Error first 20% | 8 | 1 | 7 | 7 |
| Uniform 20% | 32 | 0 | 32 | 31 |
| UniSage adapter 20% | 11 | 1 | 10 | 7 |

The 20% cap changed neither of the two original diagnoses in [0333](https://nazeeh111.github.io/Manyworlds/#results/mw_20/0333) and [0384](https://nazeeh111.github.io/Manyworlds/#results/mw_20/0384). Both were wrong. In each window, five singles and 200 pairs could previously reverse the answer. None could after retention. In 0333 the first disagreement occurs on trace 15. Removing it from the full input gives charge, the injected service. The capped input still gives catalog. The cheapest archive with the restoration guarantee needed 22,698 bytes. That exceeded the 19,927-byte cap.

At 10%, [0250](https://nazeeh111.github.io/Manyworlds/#results/mw_10/0250) went from a correct charge diagnosis to a stable stock error. Only four traces and 9,244 of 110,466 bytes remained. A stability guarantee on what's left cannot certify that important evidence survived sampling.

These paired counts are an additional analysis of the frozen results. The [policy replay](../round2/policy_check.py) uses the saved trace selections. It recomputes each distinct local deletion directly from raw spans and logs, then maps every original deletion to the retained positions it touches. This also covers deleting only discarded traces, which leaves the input unchanged. See the [reproduction guide](reproduce-v2.md#independent-policy-replay).

The [completed replay](../v2/results/policy-check.json) covered 1,650,104 local masks and re-encoded 49,458,644 surviving traces. Mapping those masks back to the original 48 positions gave 18,078,720 policy decisions. All 108,472,320 service scores matched the optimized batch exactly. These comparisons include repeated projections and the original full policy. They do not count as additional independent incidents.

### What was actually run

The [static Collector run](../v2/results/collector.json) used Contrib 0.167.0 across all 36,864 traces. All emitted span and joined log identities matched the rule. It kept 20.41% of test bytes. Its 20% limit applied when fitting on training data. It gives no hard storage ceiling on new windows.

The [UniSage adapter](../experiments/unisage.py) uses the original [pinned analysis and sampling code](https://github.com/zhouruixingzhu/UniSage_Sampling/tree/0175dc55bb77606204b09dc751035765b81976eb). It processes one completed logical window with fixed log templates, no separate metric feed, product ranking, cross-modal propagation when available and a whole-trace budget. There was no usable anomaly ranking in 99 windows, which used the adapter’s edge-case ordering. This is a comparison of retained evidence under a common downstream model. It is not a replication of the paper's separate log quotas or original benchmark.

## Verification cost

Each native method sees the same encoded integer votes and must return the same minimum depth or stability result. All include rank preprocessing. The dense batch uses exact score updates, the support batch removes irrelevant masks, the early-exit scan stops at the first possible reversal, and the last two receive the same worst-score test. Numbers here are median elapsed microseconds per incident across five order-randomized rounds of 32 calls after warm-up.

| Method | Dense batch | Support batch | Early exit | Bounded batch | Bounded search |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 10.251 | 2.535 | 36.169 | 1.963 | 1.961 |
| Minimum archive | 0.962 | 0.928 | 0.867 | 0.684 | 0.685 |
| All scores | 3.203 | 2.009 | 3.959 | 1.482 | 1.483 |
| Collector rule | 1.573 | 1.249 | 1.456 | 0.997 | 0.995 |
| Head 20% | 1.324 | 0.809 | 0.835 | 0.710 | 0.708 |
| Manyworlds 20% | 1.602 | 1.293 | 1.684 | 0.949 | 0.952 |
| Error first 20% | 1.535 | 1.099 | 1.118 | 0.893 | 0.892 |
| Uniform 20% | 1.304 | 0.791 | 0.818 | 0.695 | 0.695 |
| UniSage adapter 20% | 1.555 | 1.111 | 1.153 | 0.906 | 0.904 |

On full windows the bounded search was about 5.2 times as fast as the dense batch. Against the support-restricted batch the ratio was only 1.29. With the same quick bound, **batch and branch were effectively tied**. The bound accounts for most of the gain over dense evaluation. The figures do not support attributing it all to search-path merging.

### What one read costs

| Policy | Select ms | Encode ms | Audit µs | Replay ms | Select + replay ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 0.000 | 50.174 | 1.961 | 50.175 | 50.175 |
| Minimum archive | 370.211 | 0.667 | 0.685 | 0.668 | 400.700 |
| All scores | 73.939 | 6.607 | 1.483 | 6.609 | 173.077 |
| Collector rule | 28.747 | 2.300 | 0.995 | 2.301 | 84.884 |
| Head 20% | 0.141 | 2.114 | 0.708 | 2.115 | 3.544 |
| Manyworlds 20% | 374.317 | 1.827 | 0.952 | 1.828 | 432.432 |
| Error first 20% | 276.976 | 1.916 | 0.892 | 1.917 | 312.226 |
| Uniform 20% | 74.258 | 2.105 | 0.695 | 2.106 | 139.146 |
| UniSage adapter 20% | 34,479.879 | 1.529 | 0.904 | 1.530 | 34,480.974 |

The audit column times the bounded native calculation after encoding. Replay adds re-encoding. The last column includes the policy's applicable selection work as well. It is the median of per-window totals, so it need not equal the sum of the displayed medians. The Collector row times the Python selection predicate, with the actual Collector validated separately. A single read including selection was slower for the minimum archive than for full telemetry.

Wall measurements on this shared host include long scheduling pauses. The UniSage orderings ran in four worker processes alongside other experiments. Do not turn ratios of their wall times into service throughput claims. The [machine-readable summary](../v2/results/summary.json) includes high percentiles and paired differences.

### Supplemental CPU check

We retimed the same five C++ methods with a per-thread CPU clock on every original and minimum archive. The order rotated through all five starting positions. Each sample amortized one call over 64 runs and kept the median of five rounds. This removes descheduled time from the measurement. It includes a small amount of wrapper and scratch allocation cost.

| Evidence | Dense batch | Support batch | Early exit | Bounded batch | Bounded search |
|---|---:|---:|---:|---:|---:|
| Full | 8.325 µs | 2.144 µs | 24.261 µs | 1.616 µs | 1.595 µs |
| Minimum archive | 0.841 µs | 0.809 µs | 0.721 µs | 0.589 µs | 0.584 µs |

The CPU results confirm the main comparison. Once both methods have the tight bound, the extra advantage of branching is small. [All 768 CPU measurements](../v2/results/cpu.json)

A second check reran selection, re-encoding and the **portable** audit on 24 incidents, one at the midpoint of each 32-window block. The original UniSage rankings and every selected set were reproduced. The following figures use median thread CPU **milliseconds**. These figures exclude the independent receipt check and sampler setup. The sample is too small for a deployment throughput claim.

| Policy | Select | Replay | Select + replay |
|---|---:|---:|---:|
| Full | 0.000 | 3.661 | 3.661 |
| Minimum archive | 8.750 | 0.393 | 9.419 |
| Manyworlds 20% | 8.792 | 0.624 | 9.636 |
| Error first 20% | 5.687 | 0.733 | 6.414 |
| Uniform 20% | 3.140 | 0.760 | 3.822 |
| UniSage adapter 20% | 686.371 | 0.634 | 687.184 |
| Collector predicate | 2.133 | 0.757 | 3.018 |
| Head 20% | 0.125 | 0.663 | 0.818 |

The archive reduced portable replay from 3.661 to 0.393 ms in this sample. Selection raised the one-read total to 9.419 ms. The case for it is storage savings and repeated inspection. The 24-case timings alone do not establish an end-to-end benefit for a single read. [Raw component times](../v2/results/selection-cpu.json)

The [optional native archive search](obstructions.md) matched all 768 minimum byte prices. It sometimes chose different but equally cheap records. It did not replace the preregistered policy or the independent checker.

## Limits of the evidence

The window is the statistical unit. The intervals use Wilson scores for a single proportion and a paired normal approximation for differences. Exact two-sided paired sign tests are included in the summary. No multiplicity correction is applied. Repeated measurements on one machine and one workload family can be correlated. Individual deletion masks are never treated as independent incidents for accuracy.

These tests measure the consequences of lost evidence. Whole-trace removal is different from corrupting fields inside a surviving trace. Model stability and storage equivalence do not measure downstream human debugging success. The exact archive retained only 66.1% of the calls affected by the injected fault, which matters for other investigations. The [external study](transfer-results.md) found lower accuracy and seven stable errors in 49 later windows.

[Protocol](plan-v2.md) · [Per-window data](../v2/results/README.md) · [Run the experiments](reproduce-v2.md) · [Original study](results.md)
