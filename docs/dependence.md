# How much risk can the same loss statistics hide?

Take [incident 0027](https://nazeeh111.github.io/Manyworlds/v3.html#outages/paired/0027). Give **each trace** a 19% chance of loss. Also fix **every probability for the total number lost** to exactly what independent losses would produce. Does that determine how likely the diagnosis is to change?

No. For this incident, the independent answer is **5.36855%**. A different, explicitly constructed distribution makes it almost **38%**. A third makes it as small as the probability of losing all 48 traces, about **2.40 × 10⁻³⁵** as a probability. Neither the marginal rates nor the full histogram of the number missing distinguish these pipelines. Which traces disappear together matters.

The endpoints are attainable optima for the fixed model on this window. The real telemetry pipeline has no estimated loss rate in this study. This is an exploratory calculation added after the replication became public. A different distribution is allowed for every window. The mean upper endpoint across incidents describes an adversary who sees each incident. It does not describe a single fitted loss process.

[Try the two patterns](https://nazeeh111.github.io/Manyworlds/v3.html#outages/paired/0027) · [Exact certificate](../v3/paired/example/dependence.json) · [All bounds](../v3/paired/results/dependence.json) · [Check the proof](../check_dependence.py)

## What is being optimized

Let $D$ be a set of deleted positions and let $F(D)$ be 1 if the answer changes and 0 otherwise. A newly unsupported answer counts as a change. An unsupported original answer is unresolved. Write $n$ for the number of traces and $p$ for the common loss rate. Each unknown $x_D$ is the probability of deleting exactly that set.

Maximize or minimize the sum of $x_D F(D)$. Require nonnegative probabilities and two families of equalities.

* For each trace $i$, the sum of $x_D$ over sets containing $i$ equals $p$.
* For each size $k$, the sum of $x_D$ over sets of size $k$ equals $\binom{n}{k}p^k(1-p)^{n-k}$.

The second family includes zero and full loss and already forces the total probability to be one. Conditional on a particular size, the individual traces need **not** have equal loss probabilities. The probabilities are matched across the entire experiment. This distinguishes the problem from optimizing separate uniform-size subproblems.

## A short proof with two parts

**Show that the endpoint can happen.** A mixture lists a small number of deletion patterns and an integer mass for each. Equal votes from the same service and channel form a type. Inactive traces form one more type. Within a type, each subset of the stated size is equally likely. Each trace in that type has the same chance of disappearing. Its loss probability is the expected deleted count divided by the number in the type. The checker verifies every marginal, the full histogram, the scores on each pattern and the resulting change probability by integer arithmetic.

This reduction loses no solutions. Permuting identical ballots preserves the outcome and size. Averaging any feasible distribution over these permutations preserves its individual marginals, since all are equal. The aggregated optimization therefore has the original optimum.

**Show that no other distribution does better.** Give each deletion size a price $a_k$ and each trace a price $b_i$. For the upper endpoint the checker establishes

$$
a_{|D|}+\sum_{i\in D} b_i \ \ge\ F(D)
$$

for every mask. Every permitted distribution has the same expected left-hand side, because it fixes all the size probabilities and all the trace marginals. Each positive-mass pattern in the witness attains equality. The witness reaches a bound that no feasible competitor can exceed. For the lower endpoint, use the same argument with reward $-F(D)$. Signed prices and positive common denominators avoid all tolerances.

[The Lean theorem](../formal/Dependence.lean) proves the expectation argument for finite rational laws after clearing denominators. The same expectation argument applies with real-valued probabilities. The theorem assumes the matching feature totals, pointwise inequality and equality on the witness. It does not verify a particular output file. The independent program establishes those conditions for a supplied certificate.

## Avoiding a column per subset

There are 281,474,976,710,656 candidate masks at 48 traces. Only a few columns need positive mass. With $g$ types the size and marginal constraints need at most $n+g$ independent rows. The last type's marginal is implied by the other marginals and the mean loss count. The solver maintains a basis with that many columns.

The [integer solver](../manyworlds/v3/dependence.py) uses column generation. First it finds a feasible basis. Then it prices possible improvements to maximize the change probability, repeating for the negative reward. Its separation step reuses the architecture of the [all-subsets counter](all-subsets.md). Within one channel, take the least total price among histories that leave the same score and deletion count. The number of filled slots is determined by the number processed minus the number dropped, up to the rank. Across channels, retain the least price for each winning score, priority and deletion count. Deduplicate on those states. Inactive traces fill any remaining positions. This finds a cheapest mask at each size for each possible change bit.

All operations on a basis use integer numerators and a shared determinant. The pivot rule weights positive reduced costs by their size probability so that vanishingly small tail probabilities do not dominate the search. This heuristic affects search order only. There is no polynomial bound claimed for the number of pivots. A per-endpoint limit causes an explicit unresolved result.

The [checker](../check_dependence.py) never invokes the optimizer. It encodes the raw records independently. It enumerates every subset within each channel, computes the score by sorting, and combines the minimum prices by service and then by winning service. This gives a separate check of the global inequality. It rejects incomplete calculations. Default limits are 48 input traces, an interior rational rate with denominator at most one million, 4,000 optimization pivots per endpoint and 2,097,152 total local subsets in the independent price check. The two work limits apply to different algorithms.

## Reproduce the example

Use an unused output filename. The checker reads the original incident and the independently specified rate.

~~~sh
python3 -m manyworlds.v3 bounds v3/paired/example/incident.json \
  --loss 19/100 --out bounds.json
python3 check_dependence.py v3/paired/weights/deployed.json \
  v3/paired/example/incident.json bounds.json --loss 19/100
~~~

The *atoms* in each endpoint are pairs. Their first entry is a vector of deletion counts in the listed type order. Their second is a numerator over the shared probability denominator. The *by_size* and *prices* arrays give integer prices over *scale*. A received file must match the exact model, ordered observations and loss law. Retaining a digest separately is necessary if later checks no longer have the original observations.

## Context

[Padmanabhan, Ahipasaoglu, Ramachandra and Natarajan](https://doi.org/10.1137/21M1442504) study extremal probabilities in combinatorial optimization given marginals. [Finger and De Bona](https://ijcai.org/proceedings/2011/96) use column generation in probabilistic satisfiability. Linear programming, weak duality and column generation are established methods. The particular construction here matches both the histogram and marginals, prices masks with the same service-specific state decomposition used for diagnosis, and ships checkable mixtures and bounds for the released incidents. We make no priority claim.
