# What should be shared across counterfactuals?

The v1 [research notes](research.md) motivated a set encoder. For v2, two different questions turned out to need different kinds of evidence.

* Which **fewest traces** can change the diagnosis?
* Which **fewest bytes** preserve the answer to every allowed deletion, even if discarded evidence trickles back?

The first question seeks a counterexample to stability. The second seeks an archive that rules out a family of counterexamples. One solution does not determine the other.

## Cache identity

Serving architectures such as [PagedAttention](https://arxiv.org/abs/2309.06180) and [SGLang](https://arxiv.org/abs/2312.07104) exploit memory blocks and common prefixes. A deletion near the beginning of a causal trace narrative breaks that prefix. Research on [cache-history dependence](https://arxiv.org/abs/2610.05833) and [surrogate contexts for non-prefix reuse](https://arxiv.org/abs/2612.32638) identifies why a cache constructed for one request can have a different meaning in a second request. [LatentJoin](https://arxiv.org/abs/2612.21308) addresses workers sharing a prompt and then inspecting different evidence before joining.

The lesson we use is to state the equality that licenses reuse. Manyworlds' trace vote is a function of one complete trace, its logs and a fixed model. Dropping another trace cannot change it. Further, when two search paths have removed the same multiset of complete vote vectors, every possible continuation has a counterpart with identical integer scores. That is the join implemented in [the auditor](../manyworlds/v2/audit.py).

This choice gives up arbitrary cross-trace attention and sequence effects. It also fixes what the guarantee covers. Deleting a log inside a surviving trace, changing the service vocabulary, or adapting a baseline after each deletion invalidates the old certificate. We did not train an autoregressive model or benchmark GPU KV-cache throughput.

## Counterfactuals and explanations

[On Formal Counterfactual Explanations](https://arxiv.org/abs/2611.22010) distinguishes reasoning over closest counterexamples from finding sufficient antecedents for a change. [Optimal robust explanations for NLP](https://arxiv.org/abs/2105.03640) studies minimizing a user-defined cost while preserving a prediction under allowed perturbations. [Faster Verified Explanations for Neural Networks](https://arxiv.org/abs/2512.00164) investigates reusing work across related verification tasks. These papers provide useful antecedents for the two questions. They do not establish the particular archive guarantee used here.

Manyworlds fixes the operator to whole-observation deletion. A witness minimizes cardinality, with no assumption that every superset of a reversing mask will also reverse. For an archive the target label can be different in every deletion world. We require the same world-by-world labels even under arbitrary partial restoration. [The archive proof](restore.md) reduces this to finite inequalities, independently verified by adverse completions and a lower bound from their weighted hitting sets. We make no priority claim for the constituent methods.

## Training the first proof

[IBP regularization for branch-and-bound](https://arxiv.org/abs/2206.14772) studies training that can aid later verification. [Cascading robustness verification](https://arxiv.org/abs/2602.04236) motivates letting an inexpensive check handle easy cases first. In our setting the easy check has a special structure. Each trace can support many services but only one symptom channel per service. A single adversarial budget must be allocated among the channels.

For two deletions, the training loss can price all six allocations exactly for the true service. At inference the same minimization is a three-way merge of decreasing score sequences. Training penalizes conflicts where a strong trace also helps a rival. A small residual search handles ambiguities. The [proof notes](audit-v2.md) spell out the conditions and the ablations.

## Why a cheap bound sometimes fails

In [later incident 0019](https://nazeeh111.github.io/Manyworlds/#case/0019), dispatch initially scores 1,994 and stock scores 1,089. No single deletion can take dispatch below 1,477. Its largest individual warning votes are 517 on trace 10 and 508 on trace 11. Deleting both gives dispatch its worst score of 969. But trace 10 also helped stock, which falls to 923. The most damaging pair for dispatch **does not** reverse the decision.

| Deleted traces | Dispatch | Stock | Winner |
|---|---:|---:|---|
| None | 1,994 | 1,089 | dispatch |
| 10 | 1,477 | 923 | dispatch |
| 10 and 11 | 969 | 923 | dispatch |
| 4 and 11 | 997 | 1,089 | stock |

The [stored proof](../v2/results/checks.jsonl.gz) records eight additional states with one rejoin. Stopping at the bound returns unresolved through the requested depth and certifies only the first level. Completing the search returns traces 4 and 11. This distinction is why the model has an explicit unresolved response.

## Checking the sampling comparison

[UniSage](https://arxiv.org/abs/2509.26336) uses analysis before sampling and incorporates log and trace evidence. That makes it a meaningful comparator for an archive selected after scoring a whole incident. We run its [pinned modules](https://github.com/zhouruixingzhu/UniSage_Sampling/tree/0175dc55bb77606204b09dc751035765b81976eb) through a documented adapter. The benchmark compares priority orderings and retained observations under one common downstream classifier. The paper's distinct upstream metrics, loss targets and log quotas are outside this experiment.

The control that matters for a performance claim is the strongest implementation using the same simplifying assumptions. For that reason the trial includes a dense implementation, one restricted to support that could matter, and another given the **same** quick bound as the search. A speed difference from dense batching alone cannot be attributed to the rejoining of paths.
