# Building the archive and its lower bound together

The [prospective selector](restore.md) first optimizes an archive, then calls an independent implementation to establish its price. This supplementary experiment asks whether the optimizer can collect a usable lower bound during its own search. It was added after the trial was sealed. It cannot change the published selections, training or primary comparison.

## The observation

If restoring some of the discarded input can break an archive, that particular counterexample also rules out many other archives. Write D for a legal original deletion and E for an additional disjoint set of omissions. Suppose the full input minus D has label w, but omitting E as well changes w or loses required positive support.

Every valid archive must contain a trace from E. Otherwise restoring all observations outside E gives this same failure. Thus E is an ordinary weighted hitting-set constraint. We can use it for search and also send it to a separate checker as evidence.

## Search

1. Start with the full input as a feasible upper bound. The price is the sum of canonical OTLP trace and linked log body lengths.
2. For a partial archive, look for an already recorded omission that it misses. If no eligible trace can hit it, close the branch. A family of disjoint remaining omissions gives a lower bound by adding the cheapest available member of each.
3. Once the partial archive hits all known omissions, try to break it. At each reachable deletion world, restore all traces that can only help challengers and withhold all optional traces that can only help the incumbent. Enumerate the remaining shared-vote choices. A surviving incumbent above the undeleted rival bound makes the whole group safe.
4. On failure, try reinstating omitted traces one at a time. Accept a reinstatement only when the adverse outcome still holds. This shrinks the new constraint without assuming the label is monotone. Store the original deletion and the remaining omissions.
5. Branch on the first additional trace that hits the chosen constraint. Each child excludes the earlier choices, so the children cover all feasible extensions without overlap. If no violation exists, update the upper bound. Finish when all cheaper branches are closed.

A smaller valid archive cannot hide in a pruned branch. The price bound uses verified omission sets only. The set of omissions generated during the search may leave out many other failures and still suffice to establish the optimum.

## Independent validation and limits

[The C++17 implementation](../experiments/obstructions.cpp) returns a candidate and explicit counterexamples. [Its wrapper](../round2/obstructions.py) passes both to [check_archive.py](../check_archive.py). The checker reconstructs every base deletion world from the raw records, checks possible restorations, verifies each obstruction, and recomputes the minimum hitting cost using its own recurrence. The wrapper writes nothing on exhaustion or failed validation. A different archive at the same price is valid if independently checked.

There is no polynomial-time guarantee. The optional accelerator accepts 0–64 observations, one or three disjoint channels, and budgets up to two. It uses 64-bit masks. Default search limits are 50,000 visited nodes and 12.8 million adverse-completion tests. The portable selector remains the trial reference and requires no compiler.

```sh
python3 -m round2.obstruction_test
python3 -m round2.obstructions v2/examples/incident.json --out .work/native-example
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json .work/native-example/receipt.json --budget 2 --minimum
python3 -m round2.obstructions --compare --out .work/alternate-prices.json
```

The small-input exercise checks all subsets and restorations across 720 cases, verifies the learned omissions and the minimum hitting cost, and also tests bit 63 and bounded-search exhaustion. The [paired measurements](../v2/results/obstructions.json) use exactly the same encoded rows and prices as the portable selector. They distinguish native search alone, one complete wrapped proposal including marshalling, portable selection, and independent checking. Only the latter reconstructs features and validates both claims. The optional search should never be used to skip validation of an archive from an untrusted producer.

## Results on the original 768 incidents

The new search returned a verified optimum on all 768. In 105 cases its archive differed from the published portable selection while matching its byte price and satisfying the full contract. A minimum price need not identify a unique set. The alternate receipts total 1,111,638 canonical bytes. The original price receipts total 1,303,805 bytes.

| Work on one incident | Median CPU | 95th percentile CPU |
|---|---:|---:|
| Native search inside the wrapper | 0.025 ms | 0.597 ms |
| Wrapped native proposal, including the price proof | 0.897 ms | 2.004 ms |
| Portable optimizer, selection alone | 1.533 ms | 10.154 ms |
| Independent receipt verification | 19.439 ms | 28.547 ms |

The wrapped proposal includes argument conversion, scratch allocation and reading the cuts back into Python. Its kernel time is already included. The separate checker is much more expensive. It reconstructs the incident from raw records, examines all deletion worlds and independently solves the lower bound. These numbers do not describe an end-to-end telemetry pipeline.
