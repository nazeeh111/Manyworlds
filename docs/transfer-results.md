# What changed on unfamiliar systems

Using the adapted model, **34 of 49** later Nezha episodes received the correct service diagnosis. Seven of the errors were stable through two deletions. The model’s stability does not warrant trusting it on an unfamiliar system.

The frozen Relay table plus a fixed input mapping got 33 right. Of the five cases on which the two approaches differed in correctness, the adapter won three and lost two. That is a one-episode net gain. The small sample does not establish a reliable improvement. A simpler rule with per-service calibration got 31 right.

[Published protocol](https://github.com/nazeeh111/Manyworlds/commit/ac437dff95d93a45fbcab1f103c1d078c136002d) · [Trace and log alignment](transfer-v2.md) · [Per-episode results](../v2/results/nezha-later.json) · [Independent replay](../v2/results/nezha-check.json)

## Later days only

| Method | Online Boutique / 32 | TrainTicket / 17 | Top 1 / 49 | Top 3 | Stable correct | Stable failures |
|---|---:|---:|---:|---:|---:|---:|
| Adapted readout | 24 | 10 | 34 | 44 | 32 | 7 |
| Frozen Relay table with fixed mapping | 25 | 8 | 33 | 42 | 32 | 6 |
| Calibrated local or inbound delay | 21 | 10 | 31 | 38 | 31 | 8 |
| Inbound delay | 16 | 9 | 25 | 33 | 23 | 15 |
| Raw local or inbound delay | 14 | 10 | 24 | 35 | 22 | 18 |
| Inclusive duration | 8 | 2 | 10 | 20 | 7 | 25 |

The frozen table returned no positive evidence in one episode. Its tie prediction receives no credit. The adapted readout had positive evidence in all 49 episodes. There were ten observed services per Online Boutique episode and either 17 or 28 per TrainTicket episode. We kept every episode in the denominator.

The [earlier days](../v2/results/nezha-early.json) were used for feature design and fitting. In those data, extreme but routine delays on busy services often beat the injected service. The fixed, within-episode pre-injection baseline helped. The adapted readout still missed both later TrainTicket incidents in which it stably attributed a fault of ts-basic-service to another service.

## Masks and retained records

Six incidents had a single-trace reversal, four had a minimum of two and 39 stayed stable. The [second C++ implementation](../experiments/tracecheck.cpp) independently assembled votes from calibrated measurements, ranked the surviving votes and compared the full and projected scores for each service in **3,618,020** states. These include 15,709 single deletions and 3,602,262 pairs. All 36,545,371 full-versus-projected integer score comparisons matched. It also agreed with the portable auditor on the undeleted scores and minimum depths. These are feature-level checks. Only the prospective Relay challenge recomputes from raw span and log records on every deletion.

The adapted model's all-score projection kept 118,529,484 of 496,312,821 bytes of scored CSV records. This was very different across systems. Online Boutique used 85,490,597 of 460,681,374 bytes, while TrainTicket needed 33,038,887 of 35,631,447 bytes. Many short TrainTicket windows leave few redundant records. The frozen Relay mapping’s projection used 29,330,193 bytes overall and scored one fewer correct diagnosis. These results are worth considering together when choosing a readout.

No byte minimum is claimed for these CSV projections. Headers and the pre-injection reference are outside the byte metric. They are not comparable to the OTLP body lengths in the controlled trial. The uploader’s logs are excluded from this release. [Pinned source hashes](../v2/data/nezha.lock.json) and the [derived feature table](../v2/data/nezha-later.json.gz) allow the experiment to be repeated without republishing sensitive text.

## Coverage

The later source files contained 49,174 trace IDs and 2,330,049 log rows. We used 19,289 traces for calibration and 15,709 for diagnosis. Another 14,002 were outside the specified intervals and 174 had a structural problem. Of the log rows, 5,392 could not be linked to a matching trace, span and service. They remain excluded. File alignment relies on the supplied injection clock, which is a source of uncertainty. The study is retrospective and all cases come from experimental fault injection.
