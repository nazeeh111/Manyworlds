# Retention on OTLP streams

The benchmark unit is one complete trace with all of its linked logs. This directory and [the window tool](../manyworlds/otlp.py) offer two policies with different guarantees. Both operate on a closed capture. Keep originals when input validation fails or independent retention requirements apply.

## Exact window policy

A finite incident supplies two newline-delimited files, one [OTLP/HTTP JSON](https://opentelemetry.io/docs/specs/otlp/) request body per line, with `resourceSpans` and `resourceLogs` respectively. Traces may span requests. The adapter groups by trace ID while retaining scope and resource metadata. The commands below create new directories. Run them at repository root.

```sh
python3 -m experiments.incident test-0017 --otlp --out input-0017
python3 -m manyworlds.otlp --traces input-0017/traces.jsonl \
  --logs input-0017/logs.jsonl --out archive-0017 --budget 2
```

The output contains `traces.jsonl`, `logs.jsonl` and `selection.json`. The last file is an audit receipt, separate from charged telemetry. The example retains six trace IDs, 13,088 payload bytes and all winning labels through two trace deletions. Use `--all-scores` to preserve losing scores as well. Use `--bytes N` to impose a hard ceiling. If required evidence cannot fit, the receipt states `"equivalence": "unresolved"`. The ordinary model can still audit what was retained.

When replaying a full-stream deletion against an archive, omit the selected IDs that exist in the archive. The [theorem](../docs/verification.md) covers precisely that intersection. For an untrusted producer, rerun selection on the originals to check the chosen set. The predicted service and the set of witnesses concern this model and this calibration.

The input profile requires lowercase hex IDs, decimal nanosecond strings, integer enum values, a service name, and logs linked to a span of the same service in the same trace. Unknown services can be carried but have no learned candidate slot. Each log must be attributable. Unsupported unlinked logs, duplicate spans, missing referenced parents and mixed IDs need separate handling. The model does not verify distributed causality, enforce every OTLP schema restriction or detect an entirely missing trace. It cannot reconstruct missing late events. Buffer to a defined incident boundary first. Production systems should retain late data separately and recalculate if a boundary changes.

## Native Collector policy

The [Collector configuration](collector.yaml) uses a [tail sampling processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.167.0/processor/tailsamplingprocessor) to keep errors and worker spans exceeding a service-specific duration threshold. It uses one collector for complete traces and file input/output. Its scope is local replay. The one-second timer is a replay setting. In a live deployment size buffers and timers from trace completion time and volume. Keep each trace's spans on one collector.

The [distillation script](../experiments/derive.py) identifies every trace appearing in **any minimum** singleton or pair on a correctly diagnosed training incident. It selects a common duration-bin cutoff maximizing F2 for these critical traces under a training-set byte ceiling of 20%, with all errors mandatory. Of 446 critical observations, the selected cutoff retained 269. The [rule](rule.json) includes the full sweep. These thresholds reflect this machine and workload.

```sh
python3 -m experiments.collector /path/to/otelcol-contrib \
  --split test --count 384 --out collector-recheck.json
```

The tested binary was [otelcol-contrib 0.167.0](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0). The replay validates the config, stages the log stream, passes all held-out traces through the real processor, compares the emitted span multiset and filters the staged logs to retained IDs. [The receipt](../results/collector.json) lists all selected trace IDs. The native configuration **by itself** writes every staged log. The joining step is necessary for the reported log and byte counts. The benchmark measures original canonical request bodies kept by that decision, excluding Collector reserialization, transient files, framing, headers and compression.

The native policy sees individual traces. It cannot express an incident-wide order statistic or certify witness preservation. It is useful when the window policy is unavailable and the resulting quality loss is acceptable. The table in [the report](../docs/results.md) gives that loss.
