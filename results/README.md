# Evidence index

The unit of analysis is a later incident. There are 384 incidents. Counts, size fractions and rates can be recomputed from the paired records without rerunning a sampler.

| File | Contents |
|---|---|
| [incidents.csv](incidents.csv) | Ground truth, top service, smallest deletion size if within budget, number of pair reversals and storage per incident |
| [policies.csv](policies.csv) | Correct and stable counts, stable errors, bytes, injected calls retained, changed masks and median kernel cost for 21 variants |
| [summary.json](summary.json) | Workload, service and fault breakdowns, confidence intervals, paired contrasts, training controls and timing distributions |
| [challenge.json](challenge.json) | Exhaustive coverage and unique-pair cases |
| [checks.jsonl.gz](checks.jsonl.gz) | Full proof, every changing singleton and pair, score-vector digest and budget 4 and 8 diagnostics |
| [cases.jsonl.gz](cases.jsonl.gz) | Retained indices, bytes, scores' winning index, solver work, latency and ablations |
| [unisage.jsonl.gz](unisage.jsonl.gz) | Upstream ordering, service ranking, setup time, fallback and timing per window |
| [collector.json](collector.json) | Actual selected trace IDs and replay results for the native Collector policy |
| [data.json](data.json) | Chronology, split counts, uniqueness and canonical telemetry totals |
| [smt.json](smt.json) | SMT-LIB query digests and Z3 responses by incident |
| [cpu.json](cpu.json) | Single-thread CPU timings with rotated order |
| [scale.json](scale.json) | Timing-only scaling study on larger groups of real traces |
| [stress.json](stress.json) | Small exhaustive oracle comparisons across 10,000 randomized matrices |
| [transfer.json](transfer.json) | Exploratory RCAEval metric-window transfer and two simple comparators |

JSONL rows are in chronological order. Machine-readable trace positions and service indices start at zero. The interactive display and worked CSV use one-based trace positions. Uncompressed JSON and compressed JSONL use UTF-8. The score digest uses little-endian signed 32-bit integers in row-major service order. The first row is the complete window, followed by each singleton and each lexicographically ordered pair.

The native kernel modes are optimized batch (`batched`), early exit (`early`), interaction groups (`groups`), early exit with the lower bound (`early_bound`), and interaction groups with the same bound (`groups_bound`). `solver_ns` covers the portable solver, including witness assembly. `select_ns` is the cost of the corresponding selection including any full-window encoding it needs. `encode_ns` is fresh downstream encoding of the surviving observation list. Costs are reused for identical retained index sets in the same incident.

The suffixes 10, 20 and 30 denote byte ceilings, and equal means the ceiling is the exact projection's cost for that case. A batched CPU time measurement cannot be reconstructed from data alone. For independent reruns compare the answers and work counts, and record new timings on the target machine.

[How to reproduce](../docs/reproduce.md) · [Interpretation and limits](../docs/results.md)
