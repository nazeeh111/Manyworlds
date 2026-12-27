# Data card

Relay is a local store workload for studying missing telemetry. A gateway sends synchronous requests over private process pipes to six long-lived workers. Each performs real Python or SQLite work. A controller introduces waits, extra computation, rejected requests and retries. The harder cohort also uses table scans, heavier ordinary requests, a different route mix, more background disturbances and fewer injected calls. The workload is generated. All spans and logs record the actual process executions. No user traces, credentials or customer data are included.

| Capture | Incidents | Incident traces | Charged OTLP bytes |
|---|---:|---:|---:|
| Training | 720 | 34,560 | 76,858,268 |
| Development | 144 | 6,912 | 15,378,651 |
| Later test | 384 | 18,432 | 39,918,537 |

The first training file line is an additional 384-trace reference without a targeted incident. It includes the same random background disturbances as ordinary traffic. It is excluded from the table. All 60,288 trace IDs are distinct. [Validation output](../results/data.json) · [Generator](../experiments/capture.py) · [Pre-collection commitment](freeze.json)

## Schema

Each `*.jsonl.gz` line contains `id` and `observations`. A non-reference line has 48 observations in request order. Each observation contains the two OTLP/HTTP JSON request bodies under `traces` and `logs`. All linked logs follow the trace on deletion. Costs are the sum of compact, canonical UTF-8 JSON bytes for the two bodies separately. The container, whitespace, evaluation metadata, transport framing and gzip compression are excluded.

Each `*.labels.json` maps an ID to injected service, fault type, shift flag and zero-based positions of the injected requests. The labels come from the private control schedule. They are used for fitting and scoring. Neither the model nor retention code consumes them at inference. Each `*.capture.json` records the seed, time interval, generator digest and the hashes of both files.

The reference, training, development and test runs are chronological. Every 24-incident block contains a shuffled service-by-fault grid. Request routes are generated before selecting among calls that actually reach the target. Counts, service exposure and background activity can still correlate with a diagnosis. The distribution is deliberately constrained. A production incident may include several causal mechanisms, partial instrumentation or no relevant fault. There is no ground truth for that setting here.

## External probe

[rcaeval-windows.jsonl.gz](rcaeval-windows.jsonl.gz) contains derived 15-second window statistics, incident identifiers and labels from 90 RE2 Online Boutique cases. Source attribution goes to Luan Pham and the [RCAEval authors](https://github.com/phamquiluan/RCAEval). The [official dataset card](https://huggingface.co/datasets/phamquiluan/RCAEval) identifies the license as MIT. See [the notice](RCALICENSE). The inputs were obtained through a [public metrics-only mirror](https://github.com/roshaaann30/root-cause-platform/tree/ab921d3132872c4aa6f2c371c4b3575f3e9e9603/data/rcaeval) and verified against the [file manifest](../experiments/rcaeval.lock.json). The manifest pins the mirror bytes used in this run. Direct byte-for-byte comparison with the original hosting provider was unavailable.

The [probe plan](../docs/transfer-plan.md) defines the feature transform and identifies its limitations. This additional file is separate from Relay, the frozen model and the OpenTelemetry experiment. The original Relay captures are provided under [MIT](../LICENSE).
