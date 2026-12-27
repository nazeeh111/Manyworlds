# Why the paths can meet again

Research notes, 27 December 2026

The design question was whether several thousand alternate diagnoses could safely share one computation. The word **safely** matters. One incorrect reused value near a tie can produce a false certificate.

## From shared attention to shared evidence

[PagedAttention](https://arxiv.org/abs/2309.06180) manages KV memory in blocks. [SGLang](https://arxiv.org/abs/2312.07104) reuses prefix states across structured requests. [DeFT](https://arxiv.org/abs/2404.00242) exploits the tree of common attention work. These techniques make a natural starting point for branching over removals. But if observation 2 disappears in a causal transformer, the hidden states for later observations may have attended to it.

[CacheBlend](https://arxiv.org/abs/2405.16444) uses selective recomputation. [KVLink](https://arxiv.org/abs/2502.16002) trains a model to use independently encoded segments and linking tokens. In 2026 [RKSC](https://arxiv.org/abs/2606.09937) explored sharing between similar reasoning branches, [Octopus](https://arxiv.org/abs/2611.06956) studied learned collaboration through shared memory, and [Nebula](https://arxiv.org/abs/2611.09474) addressed distributed position-independent caching.

Three recent preprints sharpened the problem for this application.

* [Request Order Matters](https://arxiv.org/abs/2610.05833) describes cache-history dependence under rolling selective recomputation. Here the same surviving set must have the same label regardless of which mask was just tested.
* [LatentJoin](https://arxiv.org/abs/2612.21308), submitted December 14, addresses a fork and join in which workers have shared a prompt and then read different telemetry. Position repair has to contend with dependencies on the earlier prefix and missing sibling attention.
* [Construct Before You Repair](https://arxiv.org/abs/2612.32638), submitted December 19, studies representing a reusable segment behind a surrogate context. Reduced mismatch is useful for generation. The certificate here requires a proof that any residual mismatch cannot change the winner.

Manyworlds moves the boundary. A trace can contain rich interactions among its service spans and logs, but its encoded votes are independent of every other trace. The cache is a table of integers indexed by trace and service within the current input. There is no cached causal suffix to repair. This is a small task-specific set model. The experiments make no performance claim against transformer serving systems.

[Deep Sets](https://arxiv.org/abs/1703.06114) motivates permutation-invariant processing and [FSPool](https://arxiv.org/abs/1906.02795) learns from sorted features. We pool a fixed number of strong votes to limit the effect of request volume. A backup enters the pool when a strong trace is removed. This makes joint deletions interesting while retaining a precise algebra.

## A counterfactual with explicit semantics

A contrastive explanation asks which evidence could change the decision. [Efficient Contrastive Explanations on Demand](https://arxiv.org/abs/2412.18262) connects formal explanations and adversarial robustness. [Faster Verified Explanations for Neural Networks](https://arxiv.org/abs/2512.00164) studies reusing work across related verification queries. [PointGuard](https://arxiv.org/abs/2103.03046) is a useful comparison for certification under changes to unordered sets via sampling.

We use a deterministic deletion operator on the recorded incident. Remove a trace and its linked logs, keep every surviving byte and calibration constant, then evaluate the same model. A witness minimizes the **number** of removed units. A subset that cannot be shrunk any further can still be larger than another valid witness. A search that stops after finding a convincing subset can miss the true minimum.

A different root cause in the physical system would generally produce a different trace stream. Deleting an observed request from the evidence does not simulate that intervention. The injected service remains the scoring label under every retention strategy.

## Training for the first proof step

[CROWN-IBP](https://arxiv.org/abs/1906.06316) motivates training against a tractable bound. [IBP regularization for branch and bound](https://arxiv.org/abs/2206.14772) explicitly studies training for efficient verification. Here the bound is the score remaining after deleting the two strongest votes for the true service, with each rival optimistically left intact.

For an example with true service y, let F be that reduced score, U the log-sum-exp of the rivals' full scores, V the mean nonnegative vote, and H the average of the two largest per-trace overlaps. Overlap on a trace is the smaller of y's vote and the largest other vote. After a ten-epoch ramp, training adds the following to ordinary cross-entropy.

```text
0.32 × softplus(U − F + 0.5) + 0.045 × H + 0.01 × V
```

The first term rewards a true-label margin wide enough to prove cheaply. The second discourages strong shared votes, which can make the independent bounds loose. The last discourages diffuse background scores. These are optimization incentives. All certificates are recomputed exactly after quantization. The [train script](../experiments/train.py) and [selection scores](../weights/development.json) expose the choices, including the utility penalty for transition count. We tested the combination against accuracy-only training. The contributions of the three terms individually are unknown.

## What this project adds

The proposal combines a verification-aware learning objective, two exact search algorithms and an archive that preserves an entire family of answers. This is an engineering and empirical claim. We have no priority claim for the mathematical components.

* In the general search, suffix-equivalent paths join at the same trace position, deletion count and occupied rival slots. Only the path with the most damaging accumulated margin is needed.
* For pairs the only interaction term is the difference between the first and second replacement votes. This reduces each rival to four membership groups. The optimized batch receives the same closed form.
* A separate threshold dual for the sum of the top scores, related to [Ogryczak and Tamir's formulation](https://www.math.tau.ac.il/~atamir/min_03.pdf), permits checking without the winner-prefix search.
* The same order statistics identify which traces must be available to reproduce any allowed deletion world. The [proof](verification.md) covers ties, backups and truncated search. A third formulation uses [Z3](https://microsoft.github.io/z3guide/docs/logic/intro/) to count the stronger surviving votes directly.

## How this connects to telemetry retention

[OpenTelemetry's sampling guide](https://opentelemetry.io/docs/concepts/sampling/) distinguishes early decisions from tail decisions made with more information. [Sifter](https://people.mpi-sws.org/~jcmace/papers/lascasas2019sifter.pdf) addresses representation of diverse traces and [Hindsight](https://arxiv.org/abs/2202.05769) separates capture from subsequent retrieval. [UniSage v3](https://arxiv.org/abs/2509.26336) integrates analysis before sampling with trace and log relevance, rarity and cross-modal propagation. The comparison uses its [released implementation](https://github.com/zhouruixingzhu/UniSage_Sampling/tree/0175dc55bb77606204b09dc751035765b81976eb) on the same closed windows.

Manyworlds makes a narrower promise about one downstream diagnosis and its deletion behavior. A trace needed by a human investigator, a regulatory audit, a latency estimator or another model can still be discarded. The [operations note](../otel/README.md) distinguishes exact window retention from a deployable trace rule. The [results](results.md) measure that difference.
