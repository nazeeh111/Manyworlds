# Manyworlds 2 weights

The deployable model is [joint.json](joint.json). Python inference is integer-only. The [auditor](../../manyworlds/v2/audit.py), [input decoder](../../manyworlds/v2/model.py) and [reference checker](../../check_v2.py) work offline. No pickle files or custom model downloads.

| File | Purpose |
|---|---|
| [joint.json](joint.json) | Primary three-channel model trained for accuracy and a cheap proof |
| [erm.json](erm.json) | Matched three-channel network, accuracy-only training |
| [pooled.json](pooled.json) | One-channel ablation with the joint objective |
| [networks.json.gz](networks.json.gz) | All nine selected networks as JSON float arrays with PyTorch parameter names |
| [development.json](development.json) | Both candidate ranks, selection metrics and every seed's training curve |
| [transfer.json](transfer.json) | Separate 16-feature affine readout for the [Nezha transfer study](../../docs/transfer-v2.md) |

## Training and selection

The neural models use a shared 8 → 32 → 16 → 1 encoder, 833 parameters per seed. The deployable table stores the average output of three networks on every possible input code, multiplied by 256 and rounded once. Code zero is the missing-service sentinel. The other 4,608 codes cover 24 duration levels, eight peer levels, two status values, three log severity levels and two binary alarms. Codes have no learned notion of trace identity or position. All votes are integers from 0 to 4,095.

Each service uses latency, warning and failure channels. It sums up to five positive votes per channel and takes the largest sum. The fixed service order resolves ties. The [mathematical notes](../../docs/audit-v2.md) describe the training loss, the exact lower bound and the fallback search. The [selection protocol](../../docs/plan-v2.md) and [frozen hashes](../data/freeze.json) were public before the later trial.

| Candidate | Correct / 432 | Stable correct | Stable failures | Fallback windows | Extra states |
|---|---:|---:|---:|---:|---:|
| Joint, rank 5 | 394 | 285 | 0 | 2 | 13 |
| ERM, rank 5 | 392 | 280 | 0 | 11 | 74 |
| One pool, rank 5 | 377 | 260 | 5 | 0 | 0 |
| Joint, rank 9 | 391 | 286 | 0 | 2 | 23 |
| ERM, rank 9 | 388 | 275 | 1 | 16 | 231 |
| One pool, rank 9 | 381 | 268 | 5 | 5 | 28 |

These figures are development observations. One rank-five joint seed had unusually high training loss. Keeping it follows the stated fixed ensemble rule. The rank-five joint candidate won on the development utility, with all ablations evaluated at the same rank.

## Intended use and limitations

This is a small diagnostic classifier for six services in Relay. It assumes one target chosen from basket, catalog, charge, dispatch, quote and stock. It always computes a winning class even when the input is empty. An empty or zero-support prediction is scored as failure. There is no healthy or unknown class. The guarantee concerns changing a model answer by removing observations. It cannot certify causal responsibility, the quality of the data collection system or the effects of a change to real infrastructure.

New services need an explicit input mapping, evaluation and potentially retraining. The Nezha study uses fixed per-episode reference features and separately published coefficients. It does not make the Relay JSON file a general-purpose production diagnostician.

All trained weights produced here use the [project license](../../LICENSE). [Reproduce the training](../../docs/reproduce-v2.md) · [Later trial](../../docs/results-v2.md)
