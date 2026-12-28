# Exact inference over all trace subsets

## Model and deletion unit

Give each complete trace, including all linked log records, its own position. Neither the service roster nor the duration thresholds change when a trace is deleted. A tiny trained table gives each observed worker an integer vote in the range 0 to 63. A unique positive maximum routes the trace to its winning service and one of latency, warning or failure. A zero or an exact tie emits no ballot.

For a surviving set, sort each channel by decreasing strength and add at most the first five values. The score of a service is the largest of its three sums. The first service in the sorted roster wins a positive tie. All-zero scores produce no evidence. A loss of all support is a change of outcome. If that is already the starting point, the auditor returns unresolved. Raw trace IDs serve only to address observations.

## A minimum path to any target

Consider a desired service with original score 40. An earlier rival must finish at 39 or lower. A later rival may finish at 40. Every channel of that rival must meet its threshold. For each channel, remove the strongest votes until the sum of the five strongest remaining votes meets that threshold. Because a discarded vote may have a backup, subtracting the five original values alone would not work.

Why is this optimal? Any fixed number of removals leaves a top-five sum at least as large as removing that many strongest values. So every winning deletion must pay at least the computed number for each channel. No observation occurs in two channels. These lower bounds add. Their union attains the target without deleting one of its own votes. Deleting a target vote could only reduce its score. A zero-score service cannot become a supported winner. Reaching no evidence requires deleting every active ballot.

The [Lean minimum proof](../formal/Minimum.lean) proves the sorted-list lower bound, score monotonicity and the sum of the per-channel bounds. Applying the sum as a count of distinct trace deletions relies on disjoint ownership. The [auditor](../manyworlds/v3/audit.py) returns positions and IDs. The [SMT model](../round3/solver.py) uses the original votes with explicit survival bits and counts stronger surviving votes to exclude every cheaper deletion and check every supplied witness.

## Counting all answers

Let a coefficient at degree k count the number of ways to delete k traces. Keep and delete branches contribute multiplicative factors 1 and x, respectively. A trace with no ballot contributes 1+x.

1. For each channel, process the strongest vote first. A partial state needs only the number of filled positions and their sum. Different histories at the same state rejoin by adding their polynomials. Once all five positions are filled, the remaining m traces contribute the binomial polynomial (1+x) to the power m.
2. For independent channels, the number of ways the maximum is at most a score is the product of their cumulative counts through that score. Subtract successive products to recover the distribution of the maximum.
3. Combine services in the same way, comparing positive scores and then service priority. Give zero one common bottom outcome. Sum all positive scores for each winning service. Multiply each result by the choices for the inactive traces.

With n traces the coefficients cannot exceed 2 to the power n. Evaluating at x equal to 2 to the power n+1 leaves an entire binary digit of headroom. Addition and multiplication implement exact coefficient operations with no carry. No floating-point probabilities enter the count. The output has seven rows and n+1 columns. Every column k sums to the binomial coefficient n choose k. Column zero is the original decision. The first positive column for a target is another route to its minimum deletion size.

Given a uniformly chosen deletion of k traces, divide the corresponding counts by n choose k. For independent loss with probability p, multiply each degree-k count by p to the power k and (1-p) to the power n-k, then add the products. No independence assumption is needed to report the counts themselves. A real telemetry pipeline may have correlated losses. See [grouped failures](group-plan.md).

### Complexity and limits

At fixed rank and bounded integer vote strength, the number of different pairs of filled slots and accumulated points is bounded by the rank and score range. The polynomial coefficients still grow with n. The packed implementation can use large integers. The [wide version](../manyworlds/v3/wide.py) groups repeated values and uses binomial identities for the weaker suffix. A [specialized native kernel](../experiments/census.cpp) uses 64-bit counts only for six services, rank five and at most 48 traces.

If a trace may support several services, first branch on every such trace and fix the choices inside each conditional problem. This can require 2 to the power s branches for s shared traces. The implementation returns unresolved beyond its limit. A general overlapping-cause decision diagram can also grow exponentially.

## An independent check after the original checker hit its ceiling

The original [checker](../check_v3.py) enumerates local subsets separately for each service. It explicitly reports a work-limit failure rather than certifying an incomplete enumeration. The [second checker](../check_counts.py) uses a different partition. For a channel with fewer than five survivors it counts the set itself. Otherwise take the first five surviving positions in the fixed total order. They determine the score, and the possible weaker suffixes are counted by binomial coefficients. Every subset has one such prefix. The checker then combines local outcomes by direct multiplication and enumeration of maxima. The [amendment](v3-amendment.md) explains which cases required it.

## Why two survivors can certify every future score

Fix one service and two encodings with nonnegative weights, one channel per observation for that service and the same rank of at least two.

* One surviving trace reveals its weight for that service.
* For two positive weights, the pair score is their sum if they share a channel and their maximum otherwise. The two possibilities are distinct. Equal pair scores therefore identify exactly the same partition of positive observations, up to a renaming of the channels.
* Equal weights and the same partition imply equal scores on every surviving subset. The argument applies separately to every service. It even works if one observation was originally shared by several services.

The [Lean proof](../formal/TwoSurvivors.lean) expresses a score by whether a coherent subset of size at most the rank can reach each natural threshold. It proves the necessary and sufficient statement for arbitrary finite lists. The executable checker additionally compares the encoded channel identities. The theorem would fail for arbitrary interactions across observations. Checking only near-full inputs is a different experiment.

## The pivotality calculation

A trace is pivotal for a set of other observations if adding it changes the winner. With exclusive ownership, adding a ballot can only change the winner to its owner. So its pivotal count equals the owner's win count with the trace present minus that with the trace absent, conditioning on the same number of other deletions. Average the conditional probabilities equally over the n possible arrival positions to get the ranking weight. An inactive observation always has zero weight.

The [reverse sweep](../manyworlds/v3/reverse.py) computes this for every observation in a channel together. First find the number of rival completions consistent with a win at each possible channel score. Accumulate these completion counts backward through the channel states. On each transition, multiply the number of histories reaching its state by the difference between its keep and drop continuations. The result counts pivotal histories at every deletion size. A saturated prefix has zero contribution. The ranker's knapsack maximizes the sum of these individual weights, subject to a physical byte budget. That is a particular utility. It does not maximize human debugging value or necessarily preserve the most injected requests.
