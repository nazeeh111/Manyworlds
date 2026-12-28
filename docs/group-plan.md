# Correlated loss addendum to the replication

This supplementary question was added after the first triplet study and before collecting the second cohort. It shares the replication's publication commitment. Its implementation and tests are also listed in the [separate digest file](../v3/paired/group-files.sha256). Only the ten-window integration run was used to exercise the new mechanism before the commitment.

## Hypothesis

At equal marginal probability of loss, plausible grouping of lost traces can give a different probability of changing the diagnosis. A rival account is that the number of unavailable records explains most of the effect. We will measure the direction and magnitude, including windows where grouping helps preserve the original label. The test is sensitivity to specified laws. We have no measurements of actual exporter failure probabilities.

## Four exact experiments

Using each 48-trace window, define six route groups by the gateway operation and twelve successive groups of four requests in capture order. Every observation belongs to one group of each type. A group failure removes every observation in that group, including its linked logs. An overlapping deletion is applied once.

1. Each individual trace disappears independently with probability 19%.
2. Each route disappears independently with probability 19%.
3. Each group of four disappears independently with probability 19%.
4. Each route and each group of four disappears independently with probability 10%.

The last law gives a trace two independent ways to disappear. Its survival probability is 0.9 times 0.9, or 0.81, so all four laws have identical individual loss probability. The number of missing traces can vary across laws. Hold the weights and trace-local inputs fixed.

Build a reduced ordered decision diagram, with sorted routes followed by successive batches. Merge identical surviving active sets, eliminate irrelevant tests and close a branch when its immune votes alone keep the leader above the maximum possible rivals. Count all outputs at each cause cardinality. Compute exact probabilities by rational weighted traversal. Check every one of the 262,144 assignments in every window by a separate compiled evaluator that directly computes unions and service scores from the independently encoded trace ballots. Test the single-axis marginals by restricting the opposite variables to no failure. Record any unresolved compilation or disagreement. Count the space needed for a canonical JSON group map separately from the score archive.

## Reporting

The 768 injected cases are primary. The other 192 controls are checked for arithmetic agreement but do not have a target service. Report mean probability of changing the original label, mean probability of the correct service, probability of losing all evidence, the range of paired differences from independent loss, and the number of cases where a single group failure can overturn a result stable through two individual deletions. Use the largest absolute difference between the overlapping and independent change probabilities, with collection order as tie break, as an illustration with known selection bias. Report node counts and compilation and enumeration costs separately. The reduction can still be exponential in the number of causes.

## Additional computational comparison

The initial timing comparison found that full enumeration of individual trace influence was expensive. On the fresh cohort compare the same per-trace pivotal counts from conditional re-evaluation and one reverse sweep per channel. Compare every coefficient for every trace, then check the index and 20% archive against the original selection. Alternate the CPU timing order between cases. Independently compute all seven outcomes at 49 deletion sizes with a fixed-width C++ kernel. Its input is the already encoded 48 ballots. Measure the median thread CPU time per call in five rounds of 32 after a warmup. Evaluate coefficient equality on controls too. Compare these costs to the corresponding Python all-size and influence queries. Treat the initial triplets as exploratory data for this addition. A minimum depth check has a different output and is timed separately.
