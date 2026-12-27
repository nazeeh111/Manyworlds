# Once the observations disappear

[Replay every incident](https://nazeeh111.github.io/Manyworlds/) · [Plan](plan.md) · [Per-incident data](../results/incidents.csv) · [All policies](../results/policies.csv) · [Full statistics](../results/summary.json)

**The model diagnosed 355 of 384 later fault windows correctly.** Retaining 20.054% of the original OTLP bytes with a variable archive size preserved all the model's answers through two trace deletions. That includes the wrong answers. A separate policy under a strict 20% ceiling diagnosed 348 windows correctly.

The measurement is from six local service processes behind a gateway. It is evidence about model sensitivity to missing traces on that workload. The [metrics-only transfer check](#transfer-to-rcaeval) gives a reason to be careful about deployment elsewhere.

## The timeline

We recorded 720 training and 144 development incidents and used a separate 384-trace reference window. After training, we pushed the [model, selectors, challenge and protocol](https://github.com/nazeeh111/Manyworlds/commit/6096d45c16eb06ff08a998062d37e101f578fa43) to GitHub. We read that commit back, checked [the freeze](../data/freeze.json), and started new processes for the later test. [Capture metadata](../data/test.capture.json) places the start at 07:37:24 UTC on December 27, 2026. All 384 test incidents are included. No test case was used for model or rule selection.

The later capture contains 18,432 traces, 86,016 spans and 20,911 logs. No trace ID appears in two windows. Each half contains 32 cases per injected service. The second half changes routes, request sizes, disturbance and injection rates, and replaces the CPU-loop fault with database scans. [Input validation](../results/data.json) checks the labels against service calls and chronology. The stimulus and injection labels come from the generator. Computation, process communication, span timing and resulting logs are measured.

## Minimum sets and the independent challenge

The operational budget is two complete traces with linked logs. For each incident the oracle independently recomputed 1 original, 48 singleton and 1,128 pair inferences. The implementation parsed IDs once and stored raw host, timestamp, status and severity fields. It then rebuilt every surviving trace's features and votes and sorted the service columns anew in each world. That was **20,809,728 survivor encodings**. [Fresh inference](../experiments/fresh.cpp) shares no prediction code with the [batch kernels](../experiments/kernels.cpp).

| Result at budget 2 | Incidents |
|---|---:|
| A singleton changed the answer | 44 |
| A pair was necessary and sufficient | 55 |
| Stable and correct | 284 |
| Stable and wrong | 1 |
| Unresolved | 0 |

All **451,968 score vectors** matched exactly. All 384 proofs passed the independent checker. The diagnosis-preserving archives matched every winning label after projecting each deletion set onto the archive. The all-score variant matched every integer score. [Challenge summary](../results/challenge.json) · [All receipts](../results/checks.jsonl.gz)

Three cases had exactly one reversing pair and no reversing singleton. The earliest correct one, [test-0017](../examples/README.md), is the worked example. The separate [Python replay](../examples/worlds.csv) reproduced all six service scores in all 1,177 states. For [test-0202](../results/incidents.csv), the true fault was a charge retry, yet quote led even after every allowed removal. **That stable error is a failure.** The table's stable-correct share is 284/384, or 73.96%, with a 95% Wilson interval of 69.35–78.10%.

[Z3 5.5.0](https://github.com/Z3Prover/z3/releases/tag/z3-5.5.0) independently evaluated a third encoding from the scalar checker's votes. It found 384 satisfiable base queries, 99 satisfiable witnesses, 384 unsatisfiable searches for a reversal within the claimed safe depth, and one unsatisfiable search for a different reversing set in the worked example. The [SMT queries](../experiments/smt.py) count higher surviving votes directly. This is a check on the decision rule conditional on the encoded votes. [Solver record](../results/smt.json) · [Runnable example](../examples/pair.smt2)

## What storage buys

Every score uses the same joint model downstream. A retained unit is indivisible. The table charges original, canonical UTF-8 OTLP/HTTP JSON message bodies for both signals. Each selection sees its permitted information without access to the injected service or positions. A second column of results tracks how many of the 2,351 calls actually exposed to the injected fault survived. High diagnostic accuracy can coexist with incomplete retention of faulted requests.

| Policy | Bytes | Share | Correct / 384 | Stable correct | Stable wrong | Faulted calls kept | Median verify, µs |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full | 39,918,537 | 100% | 355 | 284 | 1 | 2,351 | 2.655 |
| Exact label archive | 8,005,263 | 20.05% | 355 | 284 | 1 | 2,193 | 1.605 |
| Exact score archive | 15,368,184 | 38.50% | 355 | 284 | 1 | 2,247 | 2.001 |
| Collector rule | 8,115,898 | 20.33% | 302 | 206 | 7 | 1,689 | 1.557 |
| Head, 20% probability | 8,097,901 | 20.29% | 236 | 49 | 9 | 463 | 1.667 |
| Uniform, 20% cap | 7,635,128 | 19.13% | 230 | 51 | 7 | 453 | 1.682 |
| Error then latency, 20% cap | 7,680,700 | 19.24% | 280 | 149 | 3 | 1,104 | 1.648 |
| UniSage adapter, 20% cap | 7,655,735 | 19.18% | 274 | 165 | 9 | 1,191 | 1.675 |
| Manyworlds, 20% cap | 7,673,646 | 19.22% | 348 | 283 | 1 | 2,090 | 1.549 |

Verification here measures the native grouped decision kernel on retained votes. Selection, decoding and proof checking are separate costs below. There were no unresolved decisions or empty inputs in this table. The Collector selected 3,441 traces in an actual replay, with 16,419 spans and 5,420 linked logs. [Collector receipt](../results/collector.json)

**A mean near 20% is different from a 20% ceiling on every incident.** The exact label archive required 4–19 traces and would exceed the fixed ceiling in 154 of 384 incidents. Under the hard ceiling, the capped ranking differed from the full label in 21,787 deletion worlds across 61 incidents. No equivalence guarantee is claimed in those cases. Matching each incident's cap to the exact archive's size gave 214 correct for uniform, 277 for error-first and 266 for UniSage. Unused space varies with the sizes of the indivisible observations.

| Fixed cap | Uniform correct | Tail correct | UniSage correct | Manyworlds correct |
|---|---:|---:|---:|---:|
| 10% | 197 | 210 | 198 | 341 |
| 20% | 230 | 280 | 274 | 348 |
| 30% | 246 | 316 | 298 | 352 |

At 20%, Manyworlds gained 84 incidents and lost 10 against UniSage, a paired difference of +19.27 percentage points. A nominal 95% block bootstrap interval was +14.84 to +23.44 points. Against error-first the difference was +17.71 points (+14.06 to +21.61). We resampled 24-incident blocks within each workload half 10,000 times. Sixteen blocks on one host are limited evidence. These intervals describe this run and do not adjust for multiple comparisons. Deletion masks were never treated as independent incidents.

### What the UniSage comparison covers

The [adapter](../experiments/unisage.py) loads the [pinned upstream modules](../experiments/unisage.lock.json) for trace and log detection, self-latency, responsible-service attribution, trace localization, log grouping, rarity, topology, latency, score composition and cross-modal propagation. The reference is the same pre-incident window. We use the released product score with latency and trace ID tie breaks. Sixty windows had no nonempty ranking and used edge scores. An incident is one analysis window, with log rates normalized to two logical minutes to avoid undefined single-event rates. The observed durations remain unchanged. There are no metrics or variable log templates in this local store. Traces and their linked logs travel together and consume one byte budget. These adaptations enable the same downstream input format. Scores are specific to this comparison, not a reproduction of [the authors' own data or reported rates](https://arxiv.org/abs/2509.26336).

## Verification-aware training

| Model | Rank | Correct | Stable correct | Stable wrong | Windows needing search | DP transitions |
|---|---:|---:|---:|---:|---:|---:|
| Joint training | 7 | 355 | 284 | 1 | 4 | 1,870 |
| Same-rank accuracy-only | 7 | 357 | 280 | 1 | 16 | 8,928 |
| Best development accuracy-only | 12 | 355 | 282 | 1 | 23 | 35,802 |

Joint training reduced transitions by 79.1% against the same rank. It got two fewer diagnoses right and four more correct stable results. The paired accuracy difference was −0.52 points (95% block interval −2.08 to +1.04). A general accuracy advantage is unsupported. The cheaper first proof is the clearest gain. The number of transitions is deterministic. It excludes sorting and parsing. The group kernel is a separate pair-specialized method.

| Budget | Stable correct | Stable wrong | Fallback windows | Transitions | Joined paths |
|---|---:|---:|---:|---:|---:|
| 1 | 334 | 6 | 1 | 251 | 139 |
| 2 | 284 | 1 | 4 | 1,870 | 1,070 |
| 4 | 173 | 1 | 11 | 9,030 | 5,238 |
| 8 | 52 | 0 | 25 | 61,477 | 35,781 |

These are the general auditor's counts. A join is another incoming transition to an occupied state. At budget four, incident 0007 returns unresolved through three when the transition allowance is zero. With the default allowance it finds a four-trace reversal. [Reproduce the limit test](reproduce.md#three-auditor-outcomes)

## Timing boundaries

For every window the C++ kernels start with identical cached integer votes and redo identical partial sorting. They finish at stability through two or the minimum deletion size. The batch is an optimized contiguous loop using singleton losses plus the exact pair interaction. It avoids re-encoding, padding masks, calling Python per pair or materializing full raw inference. Early-exit scans stop after finding a witness at the first open depth. Both that scan and the four-group search get a second run with the same cheap bound.

| Full 48-trace window | Median elapsed, µs | 95th percentile elapsed, µs | Median thread CPU, µs |
|---|---:|---:|---:|
| Optimized batch | 16.984 | 1,122.428 | 15.141 |
| Early-exit scan | 9.545 | 375.325 | 9.550 |
| Grouped pairs | 3.357 | 9.169 | 3.450 |
| Bounded early exit | 2.707 | 5.390 | 2.772 |
| Bounded groups | 2.655 | 4.698 | 2.724 |

The two bounded methods were almost tied. Sharing the bound matters. The elapsed median difference against the batch is about 6.4× for this kernel. [Thread CPU rerun](../results/cpu.json) · [Scaling observations](../results/scale.json) · [Benchmark source](../experiments/kernels.cpp)

The separately timed portable search, including witness construction on prepared votes, took 45 µs at the median on full windows and 18.2 µs on the exact archive. Full audit including canonical binding to input and weights took 194 ms at the median. Independent proof checking took 348 ms. The independent fresh oracle covering all 1,177 states took 441 ms. The different timing boundaries serve different purposes.

| Policy | Selection, ms | Decode and portable search, ms | Combined replay, ms |
|---|---:|---:|---:|
| Full | 0 | 33.06 | 33.06 |
| Exact label archive | 14.77 | 0.93 | 38.98 |
| Error-first, 20% cap | 13.83 | 0.97 | 92.46 |
| UniSage adapter, 20% cap | 21,999.77 | 1.14 | 22,050.31 |
| Manyworlds, 20% cap | 58.91 | 1.07 | 129.93 |

These are medians of separate per-case measurements and their per-case sums. Medians do not add. Selector costs include input encoding for model-based policies and wire sizing for byte packing. They exclude file transport and initial process setup. The UniSage adapter includes its Python, pandas and scratch-file work, with three case shards running concurrently. Full and archived decoding start with already parsed JSON objects. The exact policy **increased** the median cost of one collection-plus-replay pass on this machine. Its benefits here are storage and subsequent replay.

The measurement host was a shared Apple Silicon Mac with Python 3.12, CPU Torch and Apple Clang 21. Timing varied sharply with scheduling and concurrent work. Reported elapsed times should not be used for production capacity planning or cross-implementation throughput claims. The independent thread CPU check rotates method order across five rounds of 40 calls per incident. The separate scaling run joins multiple real windows for size only. Its inputs mix faults and its elapsed measurements show large outliers. Neither is used to select the model.

## Shift and external validity

Full accuracy fell from 183/192 in the initial half to 172/192 in the changed workload. Correct stability fell from 159 to 125. At the fixed 20% cap Manyworlds got 183 and 165 right, respectively. Fewer manifestations, changed routes and unfamiliar database scans all differ together. The run cannot attribute the effect to any one of them.

## Transfer to RCAEval

A [separate protocol](transfer-plan.md) applied the frozen vote table to standardized metric changes in 90 [RCAEval](https://huggingface.co/datasets/phamquiluan/RCAEval) Online Boutique incidents from a [metrics mirror](https://github.com/roshaaann30/root-cause-platform/tree/ab921d3132872c4aa6f2c371c4b3575f3e9e9603/data/rcaeval). Each deletion removes a 15-second window after the known injection time. This probe has no traces or linked logs and uses no test-time fitting.

| Candidate services | Correct | Stable correct | Stable wrong | Largest change correct | Clipped sum correct |
|---|---:|---:|---:|---:|---:|
| Five benchmark targets | 74 | 69 | 8 | 78 | 74 |
| All eleven with CPU data | 71 | 65 | 12 | 73 | 66 |

The largest-change heuristic won both comparisons. Stable errors were much more common than on the local store. These data do not support substituting the trace model for a metrics specialist. [Per-case results](../results/transfer.json)
