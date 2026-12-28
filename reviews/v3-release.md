# Manyworlds 3 release review

This is a technical self-review backed by distinct reference implementations and a local review packet. It does not imply human peer review, third-party custody or independent authorship.

| Claim being checked | What could invalidate it | Evidence and decision |
|---|---|---|
| Smallest deletion, including ties | A cheaper or malformed witness, score drift, accepting no evidence | Fresh raw removal and survivor runs for all cases, explicit prefix counts and a separate [SMT encoding](../round3/solver.py). Classifier output includes a separate no-evidence state. |
| Retaining all subset scores | Treating the same top service as identical scores, ignoring zero rows | [Two-survivor theorem](../formal/TwoSurvivors.lean), raw basis checks, decoded ballot comparison, and checks of every stored record against the original input. |
| Stability as a success | Giving credit to stable but incorrect outputs, including a new one after selection | The [outcomes](../docs/results-v3.md) separate correct stable calls, stable errors, no evidence, and disagreement. A test for changed answers stays in the report even at identical accuracy. |
| Independent count check | Dropping first-study failures or presenting an adaptive checker as precommitted | All 89 original work-limit cases remain unresolved for that check. The independent prefix approach is explicitly supplementary there and prospective in the next experiments. [Amendment](../docs/v3-amendment.md). |
| Causal interpretation | Mistaking a missing trace for intervention | Compare real matched executions and observe 184 disagreements. The unfaulted repeat may still have background or secondary disturbances. |
| Strong baseline | Comparing model-specific summaries to raw-only selectors without disclosing the information advantage | Include the timing and alarm rule, v2, optimally selected raw traces, raw-only replays, conventional and UniSage rankings, and a common index for conventional selectors in study one. |
| Compressed price | A JSON ceiling misrepresented as a compressed-storage budget | [Wire repricing](../v3/paired/results/wire.csv) found that all capped original policies exceeded their nominal ceilings on the compressed basis. New [compressed](../v3/paired/results/compressed.json) and [sparse](../v3/paired/results/sparse.json) policies use actual written lengths. The former retains all IDs. The latter does not. |
| Timing | Treating a change of representation or invocation as a universal speedup | Report dense and packed kernels separately, include bounded batches and portable readback, state the timed boundaries and count agreement. |
| Training gain | Selecting the best test performance after the fact | Keep the frozen paired deployment. Publish the stronger timing control and a separate zero-price comparison. State pricing saved work and sacrificed accuracy. |
| Outages and dependence | Correlated masks counted twice, invalid probability bounds, a sparse diagram assumed sound | Check every assignment using overlapping route and batch unions in a separate C++ program. Verify feasible mixtures and pointwise bounds using an independent local subset enumerator and integer arithmetic. |
| Reproducibility | UI rounding, altered votes, JSON key ordering and copied timing records | All 1,728 browser records are regenerated from the two studies and compared with exact counts. Preserve group variable order explicitly. Check nonzero probability mass even in rare conditional outcomes. Reject corrupted and recomputed archive checksums when supplied with the original input or a pinned digest. |

## Limits

A score archive is valid for a specific model. Neither the reader nor the checksum authenticates the producer. Independent programs share the input schema and gather evidence for the same semantics. None are a formally verified OTLP parser. Every test cohort and all fitted parameters are now public. Any new model needs fresh data to support another prospective claim.

## Local checks

Run [the reproduction steps](../docs/reproduce-v3.md). The release verifier re-aggregates both primary tables and the direct state comparison. The full mode checks fresh scores from raw input. The standalone application and audit ZIP have separate consumer checks. GitHub releases link to content pinned to a separate download revision so the distribution can include an unmodified archive of the tagged code.
