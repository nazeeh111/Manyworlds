# An exact search over symptom channels

## What the model computes

Every trace is an observation, including its linked logs. A trace encoder compares the latency of each observed service to fixed reference cutoffs. It also sees the highest peer latency bin, whether a different service raised an alarm, the local status, the local log severity and the gateway failure bit. These are interactions **inside** a trace. Erasing an entire trace cannot change another trace's features.

The [training recipe](../round2/train.py) fits a shared 8 → 32 → 16 → 1 network with SiLU hidden layers and a nonnegative shifted softplus output. Each seed supplies 833 parameters. Averaging three outputs on the finite input domain and quantizing once yields [4,609 integer votes](../v2/weights/joint.json), including a zero sentinel for a missing service. The network never sees an incident ID, a service identifier as a learned feature, or the injection controls. The service name selects fixed reference cutoffs and the column to update.

For each service, a trace votes in at most one channel. A failed span or an error-level log chooses failure, otherwise a warning-level log chooses warning. All other votes use latency. A trace can simultaneously support several services.

```text
H(c, h, X) = sum of the r largest votes in channel h of service c
S(c, X)    = max over h of H(c, h, X)
L(X)       = first maximum S in the fixed service order
```

Here r is five. Scores are exact integers. Ties use the smaller service index even on empty input. A zero-score guess receives no accuracy credit. A minimum witness concerns changing L under missing observations. In particular, a correct certificate for an incorrect prediction is still a diagnostic failure.

## The shared budget

For a channel h with positive votes in descending order, let F(h, j) be its top-r score after deleting the first j votes. No j deletions can give a smaller score in that channel. For a fixed service, the channels have disjoint positive supports. They compete for the same deletion budget. Its **exact** lowest attainable score at depth b is

```text
min over j₁ + j₂ + j₃ ≤ b of max(F(1, j₁), F(2, j₂), F(3, j₃))
```

Taking away two votes from every channel would allow six deletions. A stronger bound comes from a single allocation. With each service's three decreasing streams of F values, pop the largest stream head and advance just that stream, dropping one of its strongest remaining traces. After j pops the largest head left is the (j+1)st largest value in the union, counting repeat values. No other allocation can remove more than j stream entries. The greedy procedure attains that lower bound and returns the actual trace IDs. If all values reach zero, further losses are immaterial.

The [auditor](../manyworlds/v2/audit.py) runs this procedure for the original winner w. Any rival c has upper bound S(c, X), because all votes are nonnegative. Let B be the maximum of these rival scores, adding one for rivals with tie priority over w. Whenever the minimum surviving w score is at least B, all deletions through that depth are safe.

At the first failing depth, replay the chosen deletions on **every** service. If the label changes, the witness is minimum by the safe shallower bounds. If the same traces also supported a rival, the replay may leave w ahead. That outcome starts the exact fallback search.

## Diverge only where a reversal is possible

At a currently unchanged state choose any highest-scoring channel of w. Keep the positive traces in its current top r. Any extension that misses all of those traces leaves that score intact. A rival can only lose votes, so this extension cannot flip the diagnosis. Every successful extension must erase at least one of those r traces.

Branch on that small set. At each new state a different channel may take the lead, so the support is recomputed. Breadth-first layers establish the minimum. Paths that remove the same multiset of complete integer vote vectors have identical survivors in vote space. They rejoin, with one concrete set of original IDs retained for replay. Rows that agree only in the winner's column cannot safely be merged.

A work limit bounds fallback states. If a layer cannot be closed, the response is `unresolved` and reports only an already proved depth. Search can still grow exponentially as the budget increases. Stability through a budget larger than the input size means every subset including empty input was covered.

## Training for the first decision

The [original design](research.md) used one pool. In v2 the training loss enumerates the six allocations of two losses across three channels for the **true** service y. Let F be the minimum of their maximum channel scores, R the log-sum-exp of the other services' undeleted logits, O the mean of the top two per-trace overlaps and V the mean unpooled vote across traces and services. Overlap is the smaller of the true vote and the strongest competing vote on a trace. During the first eight epochs the additional loss ramps from zero to

```text
0.24 × softplus(R − F + 0.35) + 0.055 × O + 0.015 × V
```

The first term encourages cheap true-label proofs. The overlap term discourages an apparent reversal that also removes a competing signal. The third encourages sparse support. They are differentiated through floating-point values. No loss term authorizes a certificate. The exact exported integer model is always rechecked.

The matched ERM comparison tests this combination. The one-channel ablation asks whether separating symptoms matters under otherwise similar training. One rank-five joint seed fitted less well than the other two. All three remain in the published ensemble as specified by the training script.

## Independent evidence

* [check_v2.py](../check_v2.py) and [checker.py](../checker.py) read original OTLP. The independent decoder uses expanded table strides and routes symptoms directly from the records. It asks how many positive votes each channel must lose to go below the tie-adjusted threshold. If this does not suffice, it enumerates all relevant deletions independently. A checker limit fails the check.
* [reference2.cpp](../experiments/reference2.cpp) repeats feature extraction from span and log arrays for every survivor of every singleton and pair. It sorts fresh ballots from scratch. The parser and service dictionary are fixed once per incident. Results are compared to the optimized [rank updates](../experiments/waves.cpp), the independent Python decoder, the auditor and the archived worlds.
* [smt.py](../round2/smt.py) expresses eligibility as fewer than r stronger votes surviving. It can ask Z3 for a counterexample to a safe prefix, a unique pair claim or [partial restoration](restore.md). A separate integer query tests whether a cheaper hitting set exists for the receipt's verified obstructions. Unused zero-vote traces can always be restored without changing any scores. The solver check was added after the prospective commitment as supplementary evidence.
* [The property suite](../tests/test_v2.py) compares the auditor with explicit subsets and tests every intermediate restoration for small inputs. The [stress run](../v2/results/stress.json) compares five native kernels to unoptimized subset scores.

The reasoning assumes the trial's finite input profile, deterministic integer operations and fixed reference calibration. The implementation has been tested independently. This is not a machine-checked proof of the Python or C++ programs.
