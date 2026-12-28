# What changed after the freeze

The [protocol and model](https://github.com/nazeeh111/Manyworlds/commit/2fa143a1af629c13e054a755367ab53431933c55) were read back from GitHub at 02:39:02 UTC on 28 December 2026. Collection started at 02:39:22 UTC. The [captured arms](https://github.com/nazeeh111/Manyworlds/commit/42fb26aaad705bb1827659bf6733092d94399b16) include all 768 plans.

## Enumeration limit

The first batch stopped at the independent checker's explicit local enumeration limit. A service owning 21 active traces already requires more than the allowed 2,097,152 local assignments when the other services are included. The most concentrated service owned 35 traces. We kept the original check, limit and data intact. [The continuation](../round3/supplement.py) calls it again on every execution. The independent check remains unresolved on 30 original, 27 repeat and 32 repair windows. This is a verification resource limit. It is separate from having no evidence for a diagnosis.

We added [a second checker](../check_counts.py) after observing this limitation. If a channel has fewer than five surviving votes, enumerate those surviving positions. Otherwise enumerate the strongest five in a fixed total order, then count all possible weaker suffixes by a binomial coefficient. Explicit histograms combine services and channels. Every subset belongs to exactly one of these categories. This checker agreed with the model on every coefficient in all 2,304 executions and with all 2,215 completed original checks. It is supplementary evidence. We also added [SMT checks](../round3/solver.py) of target distances and witnesses, and the report and paired-outcome aggregation.

The frozen v2 comparison has a separate 4,096-branch limit for shared traces. One of its 768 distributions is unresolved. All 768 original predictions are still scored. The main v3 model got 617 correct versus v2's 637 on the same inputs. A specialist that counts losses faster can be a worse classifier.

## Further experiments

After the above trial, the calibration and test arms are public development data. Any model trained on those arms needs another prospective comparison before claiming improvement. The original outcomes, including all stable mistakes and work limits, stay in this release.
