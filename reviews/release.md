# Release checks

## Can a reader reproduce the headline?

A clean public clone of [aa9f9ec](https://github.com/nazeeh111/Manyworlds/commit/aa9f9ec99e4a198d6c16dc697fe72d62e00f13aa) passed the startup commands and all 12 unit tests. We rebuilt the independent native oracle, regenerated every singleton and pair from the raw held-out data, then compared the semantic contents of all 384 challenge records. The per-case score digests, masks, proofs and work counts agreed. No timing field was used as a pass criterion.

We separately replayed all 21 selection variants in that clone using the archived UniSage rankings. All 384 per-incident result records matched after excluding runtime fields. The per-incident CSV, paired intervals and non-timing summaries matched. This second run tests the offline path. The original run executed the pinned upstream sampling code. We did not train on or select from the later split.

The full-window grouped kernel took 2.492 µs at the median in the clean replay, and the optimized batch took 15.331 µs. The corresponding original medians were 2.655 and 16.984 µs. Early exit with the same bound took 2.576 and 2.707 µs respectively. Priors about an inherently faster search would have been misleading. A large part of the saving comes from the common bound. Those numbers exclude the encoder and full proof checker.

A separate CPU retraining run reproduced the three JSON weight files and development report byte for byte. The individual float32 networks came from another run of the frozen fit routine. Recompiling each ensemble matched its 4,609 deployed entries. The trained models are defined by their integer tables. The original floating training states were transient.

## What could invalidate these results?

* **Nonlocal features.** An incident-normalized feature would invalidate independent reuse and the retention proof. The fresh implementation rebuilt 20,809,728 raw survivor representations without the cache. The standalone checker recomputes from JSON and the separate SMT encoding counts surviving votes.
* **Stable mistakes.** A sampler could make a wrong answer appear stable. The score report charges every stable mistake to the failure count, including [incident 0202](https://nazeeh111.github.io/Manyworlds/#test-0202). Counterfactual agreement and correctness are separate outcomes.
* **Mismatched budgets.** The exact archive varies by incident. The strict 20% comparison and the matched per-incident ceiling comparison have separate rows. The exact archive exceeded a fixed 20% in 154 windows.
* **Policy mismatch.** The real Collector's trace output and the separate log join matched the decisions and selected IDs. UniSage runs with one closed logical window and a joint byte budget. This documents a sampler comparison on Relay, with no claim to the original paper's throughput.
* **Narrow data.** The incident processes, route vocabulary and candidate services remain local. In the metrics-only external probe, a simple peak comparator diagnosed more cases. A new claim about another workload needs independently collected data.
* **After test access.** Treat this public test set as a regression suite. A change to the model, budget selection or policy selection requires a new prospective holdout for confirmatory evidence.

## Replay interface

The browser scoring test compares all 384 full score matrices and all projected labels. The deployed replay was exercised at 1,440, 768 and 390 pixels. Both singleton removals, their joint reversal, the archive, the stable mistake, digest recomputation, workload switching and matched ceiling were checked. The results view switches to per-policy rows on a phone. The interactive layout uses a data terminal treatment with Public Sans and a triangular deletion map. Numeric trace positions remain two digits so the rows align. The score graphic is derived from the four original score rows and uses a fixed system fallback in GitHub's image renderer.

These checks concern version 1's measured evidence and executable artifacts. They are a local engineering review with independent algorithms and a solver, without external peer review.
