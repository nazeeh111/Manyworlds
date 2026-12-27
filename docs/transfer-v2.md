# Transfer to two public microservice benchmarks

This is a retrospective test using the traces and logs of [Nezha](https://github.com/IntelligentDDS/Nezha), described by [the authors at FSE 2023](https://yuxiaoba.github.io/files/FSE23/nezha.pdf). It is independent of the [new prospective Relay trial](plan-v2.md). It asks whether the deletion mechanism can work across different service counts and whether its predictions remain useful.

## Before scoring the later days

The [input lock](../v2/data/nezha.lock.json) fixes the 610 CSV and fault-list files from [this mirror](https://github.com/Tenkey666/Nezha-trace/tree/d8140101fdb4e7dfb60d3ef9f64706f382b68470/rca_data). The files total 2,929,012,373 bytes. Raw trace archives on GitHub can overlap. We do not count TraStrainer copies as extra cases.

| Application | Fitting day | Training episodes | Evaluation day | Later episodes |
|---|---|---:|---|---:|
| Online Boutique | 2022-08-22 | 24 | 2022-08-23 | 32 |
| TrainTicket | 2023-01-29 | 28 | 2023-01-30 | 17 |

We obtained and hashed both days, inspected fault labels, dates, fault types and file alignment for both, and used only the **earlier** windows for feature development and fitting. We freeze the adapter, metrics and protocol on GitHub before reconstructing and scoring the later windows. These public records offer no prospective seal. The later and earlier days differ in fault mix, especially on TrainTicket.

## Window construction

Use all 101 injections in file order by human-readable injection time. Interpret that field as UTC. It agrees with the trace file names across the four days. Some numeric injection timestamps differ from it by roughly eight hours and some by smaller amounts. Retain the discrepancy per episode. Treat the injection start as a supplied localization cue. We do not attempt alert detection.

Each injection has three trace and three log files. Use complete requests ending before the injection to calibrate operations in that episode. Diagnose on complete requests whose root starts from 5 seconds inclusive to 65 seconds exclusive after injection, within the available files. No claim of complete interval coverage. Requests crossing the start, other out-of-range roots, repeated span IDs, reversed intervals, missing parents and nonunique roots are counted separately. A sparse incident still counts in accuracy. We do not replace an injection with a better-observed one.

Join logs on trace ID, span ID and owner. Keep the byte price of a linked row with an undecodable body and infer no severity for it. Unlinked rows are counted outside the scored observations. The charge is the actual length of the linked CSV records, including record terminators and excluding headers, across all selected traces. It is **not** an OTLP transport comparison and excludes pre-injection calibration. Reports keep the two byte metrics separate.

The candidate set is every service observed in the before and during portions of the episode. Freeze it across deletions. No candidate filtering by injectability, pod, label or target availability. A missing target or zero winning evidence receives no credit. The truth is the owner of the injected pod after removing the final two Kubernetes suffixes. The derived, publishable table contains no log bodies, span or request IDs, IP addresses or operation strings. The upstream [license notice](../v2/data/NEZHA-LICENSE) accompanies it.

## Portable features and models

For each operation and service, compare elapsed time, local time, inbound residual time, direct child count, linked log count and maximum recognizable severity to their pre-injection distributions. Local time subtracts the union of child intervals clipped to the parent. For one cross-service call, attribute the nonnegative difference in client and server durations to an incoming edge at the server. No synchronized wall clocks are required for this duration difference. This is a symptom heuristic. A slow network path need not locate the causal endpoint.

Take the component-wise maximum per service per trace. Suppress common extremes using each service's 98th percentile of the same features computed on the pre-injection traces. This matters on high-volume services. In preliminary earlier-day analysis, the five strongest raw local or edge spikes often favored the same busy service. The [feature compiler](../round2/nezha_features.py) lists the binning, smoothing and missing-value conventions. The public feature table fixes the input to the integer audit.

Score six candidates for model design on identical windows.

* **Inclusive**, **edge** and **local_edge** use the five strongest raw timing deviations per service on inclusive duration, inbound residual and the larger of local or inbound deviation.
* **Calibrated** applies the pre-injection noise floors to the same local and inbound deviations.
* **Relay** transfers the frozen Relay table through a fixed mapping to its relative duration bins and log severity inputs. No service-specific tuning or new weights. This uses a new feature mapping and is not a direct OTLP evaluation.
* **Adapted** is the primary external model. It is a shared, regularized affine readout over 16 trace features plus an intercept. It trains on all 52 earlier episodes with a two-deletion margin term. A single service vote in each trace goes to its most abnormal channel among local, incoming edge and behavioral evidence. Inference rounds the weights once, clips each integer vote to [0, 4095], and applies the same top-five max and deletion solver as Relay.

The adapter has no learned service identifiers. The [floating training procedure](../round2/fit_transfer.py) and [exact coefficients](../v2/weights/transfer.json) are public. Earlier performance is in-sample. It must not be pooled with later accuracy.

## Evaluation

Report supported top-one and top-three, stable-correct, stable-wrong and unresolved counts over all 49 later episodes, separately by application and together. Report actual bytes for the all-score projection retaining the strongest seven positive votes per service and channel. This is the conservative projection for arbitrary input lengths, without a minimum-byte claim. Compare the original and projected scores and deletion results. The external episode is the statistical unit. Cases from one application or injection sequence may be dependent.

All stable errors count as failures. The retrospective adaptation can underperform a simpler rule. Do not choose the reported readout on later outcomes. Publish the complete per-episode records, including sparse or failed windows. No inference about real production incidents, all of Nezha's metric inputs or a head-to-head replication of the Nezha paper follows from this protocol.
