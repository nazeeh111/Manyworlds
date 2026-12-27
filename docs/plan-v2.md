# Manyworlds 2 prospective protocol

This protocol fixes the second local experiment before collecting its outcomes. The original release remains reproducible at [v1.0.0](https://github.com/nazeeh111/Manyworlds/releases/tag/v1.0.0). The v1 test results informed the new design and will never be called a fresh evaluation of v2.

## Decisions before capture

Train on the original 720 Relay windows and 480 newly collected training windows. Select on the original 144 and 288 new development windows. The first reference block of 384 requests remains the only source of duration thresholds for the neural encoder. Test IDs, timestamps, labels and trial windows do not enter training or ranking. Use CPU PyTorch, three fixed seeds, 32 epochs and ranks 5 and 9. The deployed table averages the three floating outputs, scales by 256 and rounds once. Service ties resolve in ascending order. Elapsed times, errors, peers and logs are local to one trace.

Compare three new models. In the joint model every service has separate latency, warning and failure pools. A service's score is the maximum of its three top-r sums. The loss uses the exact worst surviving true-service score under one shared budget of two deletions. It also penalizes overlapping strong votes and diffuse evidence. The ERM model uses the same channels and cross-entropy alone. The pooled ablation replaces the three channels by a single one with the joint training procedure.

Choose the joint rank maximizing the following fixed development utility, then take both ablations at that rank. A stable mistake is a failure with a further utility penalty. Count every trained seed, including weak fits.

```text
(correct + 0.25 × stable_correct − 0.5 × stable_wrong
 − 0.25 × fallback_windows − 0.002 × additional_states) / n − 0.0005 × rank
```

[Deployment weights](../v2/weights/joint.json) and [development results](../v2/weights/development.json) select rank five. The frozen v1 model receives the same prospective inputs as a fourth full-data baseline. Compare v1 with v2 as complete systems. Attribute any loss-specific effects only to the matched ERM comparison.

## Later windows

Publish the digest commitment on GitHub and read back its commit before invoking the test capture. Check the local time order and digests. This is a prospective holdout on a machine controlled by the experimenter. It is neither blinding by a third party nor a claim that the public workload generator is unpredictable. No new test capture after inspecting outcomes.

Use all 768 new windows from six independent local service processes. Each holds 48 measured requests. The seed is 143873. Each stratum is balanced over six injected services and four modes. The reference workload mixes delays, CPU work, rejections and recovered retries with independent background disturbances.

| Stratum | Windows | Change |
|---|---:|---|
| Ordinary | 288 | Original route weights, load and noise |
| Shifted | 288 | New route mixture, larger baskets, more noise, fewer affected requests, SQL scans replace CPU loops |
| Overlap | 96 | Shifted plus a smaller injected fault at another service |
| Loss | 96 | Shifted with 55% worker log loss and 40% worker status omission in the capture path |

Score the primary injected service, even when a secondary disturbance is present. In loss windows compare policies against the same already-degraded input. Do not interpret a deletion certificate as covering arbitrary log or status edits. The primary endpoint is supported top-one accuracy over **all 768 incidents**. A correct prediction needs a positive winning score. A zero-evidence tie, empty input or stable wrong diagnosis earns no credit. Also report stable and correct, stable failures, counts by stratum, shifts in accuracy relative to v1 and paired nominal 95% intervals using incidents. Keep all outcomes even when a baseline wins.

## Audit

One deletion removes a trace and all its linked logs. Service vocabulary, individual features of every survivor, weights and tie priority stay fixed. Return one minimum-cardinality reversal within budget two, stable through two, or unresolved with the actually proved depth. Report budget four separately. A work limit may reduce proof coverage. It may never manufacture stability.

The sealed subset is the entire trial. Recompute all 36,864 singleton and 866,304 unordered pair deletions plus the original windows. Compare all six integer scores with zero tolerance. The independent C++ translation unit receives raw span and log records and repeats encoding and sorting for every surviving trace, without consulting cached votes or the auditor. Check the result again with the separate Python checker, including the witness IDs, minimum and safe depth. Retain score digests, witness lists, per-window receipts and any discrepancies. Select the first correct, singleton-safe case with **exactly one** reversing pair, or report the first correct singleton-safe case with its true multiplicity if none is unique. Any discrepancy blocks a successful audit claim pending diagnosis, disclosure and replay.

## Storage

The new exact archive seeks the smallest sum of body bytes among subsets satisfying a stronger condition. For every original mask D of size at most two, every intermediate set between the archive and the full input must have the same winning label after deleting D as full input minus D. A positive full winning score must remain positive. A valid archive with unproved optimality is reported separately. Verify each assertion of optimality by a lower bound from explicit failing completions and a separate minimum hitting-set computation. Re-encode the archive independently and compare every original mask by intersection.

Measure canonical uncompressed UTF-8 OTLP/HTTP JSON requests, one trace body and one log body per trace. Headers, file framing, proof bytes, local analysis scratch space and labels are outside this storage metric. Report proof sizes separately. Selection requires the complete input except for head sampling. Also report the fraction of injected traces retained, since preserving a label need not preserve every useful fact.

Compare full, the all-score projection, exact archive, a static Collector tail rule, a 20% ID head probability and four capped methods. At each of 10%, 20% and 30% of input bytes per incident, use whole-trace packing for a uniform order, error-first then longest tail, adapted UniSage and Manyworlds. Manyworlds attempts the deepest certificate that fits and then adds strong votes. Also give each of the three other rankers exactly the byte ceiling spent by the archive on that incident. No selector sees truth. Report actual bytes and label agreement over all lifted masks separately from accuracy. Recalculation for a changed input, model or budget is required.

The static approximation selects service latency thresholds for witness coverage under 20% training bytes, always retaining error traces. The ceiling applies during fitting. A single unrefined global threshold missed useful cutoffs in training. The final frozen procedure uses a finer grid and pairwise threshold moves. Test the emitted OTTL in the actual Collector, including the log join. No optimality claim applies to this rule.

Use the [original locked UniSage modules](../experiments/unisage.lock.json) with the v1 translation, fixed training reference, one logical window, duration and log RCA, product ordering, linked whole traces and deterministic tie resolution. There is no metrics stream. This measures the adapted sampling order under a common diagnostic model. Record setup and per-window processing separately.

## Computation

Compare identical encoded votes and preprocessing, with exact top-r update formulas in each C++ method. Time a dense batch, a batch restricted to possible winner support, early exit, the restricted batch with the shared floor and the bounded branch search. Shuffle order after warmup and take a median over five rounds of 32 calls. Require all methods to return the same minimum depth or stability on every timed input. Report median and high-percentile times, selection, re-encoding, portable search, audit and independent checking separately. Distinguish a single replay including collection-side selection from repeated cached checks. Host timings are descriptive and hardware dependent.

The later public trace transfer study has a separate protocol. It cannot change these weights, policies, selection criteria or test assignments.
