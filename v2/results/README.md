# Evidence index

The primary unit of analysis is an incident. Each test record has a key from `test-0000` through `test-0767`. The deployment fingerprint uses canonical JSON bytes. The freeze and release manifests use the files as stored, including human-readable whitespace.

[Read the results](../../docs/results-v2.md) · [Rebuild every result](../../docs/reproduce-v2.md) · [Verify the published digests](SHA256SUMS)

## Prospective Relay trial

| File | Contents |
|---|---|
| [validation.json](validation.json) | Reconstructed intervention schedules, input counts, unique trace identities and signal loss |
| [challenge.json](challenge.json) | Minimum depths, all stable failures, every unique correct reversing pair and archive totals |
| [checks.jsonl.gz](checks.jsonl.gz) | Per-incident proofs at depths two and four, reversing masks, fresh-inference digests, archive receipts and work |
| [sage.jsonl.gz](sage.jsonl.gz) | Input-bound priority permutations and provenance from the pinned UniSage adapter |
| [trials.jsonl.gz](trials.jsonl.gz) | Each policy's selected indices, byte costs, outcome, lifted label disagreements and timing measurements |
| [summary.json](summary.json) | Counts, nominal intervals, paired differences, time distributions and workload breakdowns |
| [policies.csv](policies.csv) | One row per workload and policy, plus aggregate rows |
| [collector.json](collector.json) | Actual Collector output counts and digest of selected positions |

Each gzip log is one JSON object per line. The `depth` field in timed policy records uses 1 and 2 for minimum reversal size and 3 as the sentinel for stability through two. A three-trace reversal is recorded separately in the four-deletion proof. All recorded stable failures earn zero diagnostic credit. The `disagreements` array counts changed labels in the undeleted, singleton and pair strata respectively. An archive can satisfy the label contract without preserving every score.

## Additional checks and experiments

The policy check counts a new stable failure when full telemetry was either correct or reversible and the retained diagnosis became stable and wrong. A case counted as `stable_wrong_lost` no longer has a stable wrong answer. It might still have a reversible wrong answer. Local masks count distinct removals within each kept set. Original masks also include requests to delete observations that were already discarded.

| File | Contents |
|---|---|
| [stress.json](stress.json) | Five C++ methods against explicit scores on 2,500 generated small and boundary cases |
| [policy-check.json](policy-check.json) | Raw replay of the 20 retained inputs per incident, projected score coverage and transitions into stable failure |
| [smt.jsonl.gz](smt.jsonl.gz) | Independent Z3 query fingerprints, solver version and individual verdicts |
| [controls.json](controls.json) | Exploratory hand-built alarm counts, longest worker and route-frequency controls |
| [cpu.json](cpu.json) | Balanced thread-CPU measurements on all full and minimum archives |
| [selection-cpu.json](selection-cpu.json) | CPU cost of selection, re-encoding and portable verification on every 32nd incident starting at index 16 |
| [obstructions.json](obstructions.json) | Independent price checks and timing for the optional native archive search |
| [nezha-early.json](nezha-early.json) | Earlier-day fitting results on two external systems |
| [nezha-later.json](nezha-later.json) | All 49 later public trace episodes with model predictions and retained positions |
| [nezha-check.json](nezha-check.json) | Independent enumeration on calibrated external trace features |

The archive price is the sum of two canonical uncompressed OTLP request bodies per trace. The optional price receipt, proof and log serialization have distinct byte costs. The Nezha experiment prices linked source CSV records and uses a separate calibration window. The two byte metrics should not be pooled.
