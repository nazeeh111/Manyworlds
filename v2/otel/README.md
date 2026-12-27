# Two OpenTelemetry retention rules

## Certified archive for a completed incident

Feed newline-delimited OTLP/HTTP JSON request bodies, one request per line, into the incident selector. Records can be split across requests. It regroups spans and linked logs by trace ID before ranking anything. Use the exact same input order to verify the receipt.

```sh
python3 -m manyworlds.v2 otlp v2/examples/otlp/traces.jsonl \
  --logs v2/examples/otlp/logs.jsonl --out .work/my-archive \
  --receipt .work/my-archive/receipt.json
```

The new directory contains trace and log streams plus the selection and optional proof. The [example](../examples/README.md) includes verification instructions. The optimizer requires a complete incident. It does not reduce the network or input buffering needed for the first decision. Do not discard the source before confirming successful export, the required depth and any receipt your workflow requires. On invalid input the command exits nonzero.

For a hard ceiling, add `--bytes 12000`. This can lower the certified depth or leave it null. If a receipt is requested and the undeleted label could not be certified, export fails. Without a ceiling, hitting a search limit returns a safe feasible archive with the optimality flag set to false. Recheck after a model, preprocessing or budget change.

## Static rule inside the Collector

[collector.yaml](collector.yaml) is a tested, file-based tail sampler for OpenTelemetry Collector Contrib 0.167.0. It retains every error span's trace and traces crossing any learned service threshold. It stages logs separately and joins them by surviving trace ID. The file replay exercises Collector behavior. It is not a drop-in production gateway.

[The training script](../../round2/derive.py) finds every minimum witness trace at depth one or two on correctly diagnosed training windows. It then fits service duration thresholds under an aggregate 20% training byte budget. Of 831 witness traces it kept 636, versus 251 using errors alone. On training it retained 25,049,123 of 125,387,805 bytes. The numerical thresholds are in [rule.json](rule.json). The stock cutoff is the maximum signed 64-bit value, effectively disabling its latency trigger. A trigger at another service or an error can still keep the trace.

Static sampling carries no restoration or byte-optimality certificate. The deployment-specific timeouts, buffering and file paths are part of this measurement setup. For live use, retain trace completeness and linked log semantics, protect the transient log buffer and calibrate on the actual service graph.

The [recorded Collector run](../results/collector.json) covered all 768 windows. It compared every emitted span and log identity with the expected selection and found zero mismatches. It retained 6,774 traces with 33,050 spans and 10,545 logs. [Run the comparison](../../docs/reproduce-v2.md).
