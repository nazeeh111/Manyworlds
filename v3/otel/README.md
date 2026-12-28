# Preserve every positive vote with the Collector

Use the paired model and [generated Collector configuration](collector.yaml) on a completed incident. This is a local file replay. The Collector supplies trace-atomic **span decisions**. Manyworlds makes the union with the log signal while it still has the original spool. Keep the spool until the verification succeeds.

The procedure consumes two newline-delimited OTLP/HTTP JSON files, one export request per line. Requests can contain multiple traces. The model uses the fixed services basket, catalog, charge, dispatch, quote and stock. The gateway is named gateway. Input must follow the supported [profile](../../manyworlds/model.py), including lowercase hexadecimal IDs, decimal nanosecond timestamps, valid span parents and logs linked to a trace, span and service. Unlinked records require separate handling. On other applications the thresholds and roster require new calibration and evaluation.

## Run without a Collector

~~~sh
x=v3/paired/example
python3 -BS -m manyworlds.v3 screen "$x/otlp/traces.jsonl" \
  --logs "$x/otlp/logs.jsonl" --out screened.mw
python3 -BS -m manyworlds.v3 export screened.mw --archive --out screened-raw
~~~

The *screen* command applies the span condition, restores log-only candidates and checks every emitted ballot against the original. There is no percentage ceiling. The binary records include trace IDs to make future deletions unambiguous. The export contains only the surviving raw bodies. For the byte-capped version use [the kit](../kit.md).

## Run with an actual Collector

The configuration was exercised with [Collector Contrib 0.167.0](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0). Use a fresh directory for the two input files and the output files. In one shell from the project root, run

~~~sh
mkdir mw-collector-run
cp v3/paired/example/otlp/*.jsonl mw-collector-run/
cd mw-collector-run
otelcol-contrib validate --config ../v3/otel/collector.yaml
otelcol-contrib --config ../v3/otel/collector.yaml
~~~

The file receiver tails its inputs. Allow the tail-sampling decision and output flush to finish. Stop the Collector with Ctrl-C. From that same directory, run

~~~sh
cd ..
python3 -BS -m manyworlds.v3 screen mw-collector-run/traces.jsonl \
  --logs mw-collector-run/logs.jsonl \
  --selected mw-collector-run/selected.jsonl --out reviewed.mw
~~~

For unattended reproduction on all recorded windows, the [transcoding experiment](../../paired/transcode.py) launches the Collector and terminates it after both output counts reconcile. It verifies the trace and span IDs for the selected spans and every staged log. The CLI checks **membership by trace ID** against the original inputs, then takes complete bodies from the original spool. It refuses a mismatch. It cannot know that the supplied original logs are complete. The trial's generation and validation code can check that because it owns the workload plans.

## Why this filter is sufficient

For each worker the classifier knows a duration bin, the largest peer bin divided by three, span status, linked log severity, peer alarm and gateway status. The [compiler](../../manyworlds/v3/collector.py) checks every possible normal cell for each candidate common threshold. The first ten bins and four possible peer codes give 40 zero votes in the paired table when all alarms are absent. The duration cutoffs translate that threshold to the six different worker clocks.

Keep the entire trace if any span has an error or any named worker reaches its cutoff. Also keep the trace when **any linked worker log has severity 13 or higher**. Every excluded trace then has only zero votes. Removing such traces leaves the model scores unchanged on all surviving subsets of the original positions. This claim assumes the trained table, a complete trace boundary, the specified log join and fixed inputs. It does not claim that raw traces excluded here are unimportant for other investigations.

## Replay evidence and cost

On the 960-window replication, the [rule and wire check](../paired/results/wire.json) selected 12,045 of 46,080 traces from spans. The log union restored 38 more. All 38 had positive votes. The final screen retained 12,083 whole traces and included every one of the 11,846 positive votes. Among the 768 injected windows it kept 4,152 of 4,158 primary-affected traces, using 30.20% of the raw JSON bytes and 34.95% of gzip protobuf bytes. This model-derived rule is exploratory. The previously frozen static policy is the comparator in the main study.

The wire experiment uses the [official file exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.167.0/exporter/fileexporter/README.md#file-format) with the [measurement configuration](../../paired/wire.yaml). It checks every ID after actual protobuf serialization. It strips the exporter's four-byte outer lengths, concatenates repeated top-level resource entries per signal and incident, then gzips the two request bodies separately at level six. For a binary model archive, it compresses the entire file once. There is no network header, transport retry or persistent database index charge. The [OTLP specification](https://opentelemetry.io/docs/specs/otlp/) describes the underlying encodings.
