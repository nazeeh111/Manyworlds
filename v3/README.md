# Manyworlds 3 release map

[Open the example](kit.md) · [All measurements](../docs/results-v3.md) · [Reproduce](../docs/reproduce-v3.md) · [Research report](../output/pdf/Manyworlds-3.pdf)

Use the paired deployment for the main replication and the command-line default. All of the older deployments stay available. A model ID is the digest of the canonical model specification, including its metadata. The byte digest of the pretty-printed file will differ.

| Intended use | Weights | Inputs and evidence |
|---|---|---|
| Default diagnosis and complete retention comparison | [Matched model](paired/weights/deployed.json), [gate](paired/weights/gate.json), [trained networks](paired/weights/candidates.json.gz) | [Replication inputs](paired/data/) · [17 policies](paired/results/policies.csv) · [All checks](paired/results/) |
| Strongest observed standalone timing control on the second and third tests | [Timing rule](paired/weights/timing-rule.json) | [Comparison](economy/results/summary.json) · [Original candidate bank](paired/weights/candidates.json.gz) |
| Direct verifier-cost experiment | [State price](economy/weights/state.json), [zero price](economy/weights/accuracy.json), [search](economy/weights/search.json) | [Fresh third cohort](economy/data/) · [Four-model check](economy/results/checks.jsonl.gz) |
| Matched repair and repeat study | [First deployment](weights/deployed.json), [initial networks](weights/candidates.json.gz), [residuals](weights/residuals.json.gz) | [Triplets](data/) · [All 30 policies](results/policies.csv) · [Verification](results/) |
| Single-file replay | [0027](paired/example/) · [0469](examples/0469/) | [OpenTelemetry rule](otel/) · [Standalone browser](../docs/v3.html) |

## Use a different model

~~~sh
python3 -BS -m manyworlds.v3 audit v3/paired/example/incident.json \
  --weights v3/paired/weights/timing-rule.json --budget 2
python3 -BS -m manyworlds.v3 spectrum v3/paired/example/incident.json \
  --weights v3/economy/weights/state.json
~~~

Use the matching weights with the checker. Model-specific indices cannot be read with another model. Only the two original deployments have fitted gates. Use the gate paired with its model. A different table is a different classifier and may produce a different reversal.

## Reading the study records

The input files named *test.jsonl.gz* contain one compressed JSON line per window or three-arm plan. The separate label and capture manifests contain the intervention assignment and file digests. Positions in evidence JSON and arrays are zero-based unless the field specifies positions for the CLI. The example CSV files and CLI use one-based numbers. The trial IDs repeat across cohorts. Always include the cohort in a case reference.

* In the [repair study](results/) the extended records store all three arms. Original checker work limits are explicit. The intervention records give the matched changes. The raw experiment, timing and original-vote outcomes are separate from the optional acceleration supplement.
* In the [replication](paired/results/) the diagnosis records also store predictions from the baselines, gate decisions and digests of both directions of fresh inference. The solver log stores the exact input digest, answers and build. The outage records store all group memberships, paths and count tables. The dependence records contain the signed price certificates and witness mixtures.
* The per-method **retention** records give decisions and costs, including original UniSage rank orders. **Replay** reopens each selection without its omitted raw bodies. **Wire** recharges those decisions under measured protobuf compression. **Compressed** and **sparse** are new exploratory selections with hard caps on compressed size. Their unresolved outcomes stay visible.
* The [third test](economy/results/) compares the same verifier with four integer tables. The timing and state metrics ask different questions. The bitset trainer only predicts the operation count. The reported state counts come from actual verification.

## Limits and licensing

The observations are local benchmark service executions. The finite roster cannot name an unknown cause, and there is no healthy class. Gates are empirical. Every proof is scoped to the fixed model and its input profile. The subset algorithms give no guarantee for replacing values, dropping individual spans, changing the service roster or changing the weights. Keep the original data if input assembly or verification fails.

Project-authored source, trained parameters and Relay captures are supplied under the [MIT license](../LICENSE). Public Sans and the inherited Nezha feature tables carry their own [font](../web/assets/OFL.txt) and [data](../v2/data/NEZHA-LICENSE) notices. External dependencies retain their own terms. The UniSage adapter installs the upstream code by pin. No third-party model API, cloud telemetry or private log archive is required for inference.
