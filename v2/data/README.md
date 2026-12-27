# Data, custody and deletion units

## Relay

Training uses 720 original windows and 480 new ones. Development uses 144 original windows and 288 new ones. The original 384-request reference block supplies fixed service cutoffs. No v1 test labels are used for training. Results of the prior experiment motivated the new architecture.

The [protocol and model commitment](https://github.com/nazeeh111/Manyworlds/commit/0a47d14ad4945dc6c6e7588902fce150336c55f4) preceded [the captured test data](https://github.com/nazeeh111/Manyworlds/commit/78e7dcc97e45b33f9f662f0710b68df838213722). The 768 later windows contain 36,864 trace observations, 171,089 spans and 41,716 linked logs. Every service call ran locally in a worker process. Inputs are measured fault injections on a controlled workload. They contain no customer or production data.

Each gzip JSON Lines file contains one complete incident per line, with an ID and an ordered list of 48 observations. An observation holds a trace request and a log request. A trace ID appears once in the incident. The raw OTLP bytes, controller assignments and capture metadata have separate files. The [validation script](../../round2/validate.py) checks chronology and digests, replays seeded intervention choices, inspects routes and worker status, and checks for ID overlap. Across both generations there are 134,016 distinct trace IDs.

| Split | Telemetry | Labels | Metadata |
|---|---|---|---|
| Additional training | [480](train.jsonl.gz) | [assignments](train.labels.json) | [digest](train.capture.json) |
| Additional development | [288](dev.jsonl.gz) | [assignments](dev.labels.json) | [digest](dev.capture.json) |
| Prospective test | [768](test.jsonl.gz) | [assignments](test.labels.json) | [digest](test.capture.json) |

Positions in the assignment files and machine-readable selections start at zero. The walkthroughs, replay and example CSV use one-based positions. Test IDs are local to a generation. Always record the model and incident digest.

Every test window has one primary intervention. In 96 overlap windows a smaller secondary incident is also injected. In 96 loss windows the generator independently suppresses worker status fields and worker logs. The saved input is the point of comparison. No label, intervention list or workload stratum enters the model or a retention policy.

Replaying captured bytes is reproducible. A new capture has new IDs, timings and scheduler behavior. The original data and models remain available under [version 1](../../data/README.md).

## Nezha

This separate [retrospective study](../../docs/transfer-v2.md) contains 52 earlier and 49 later episodes. The release includes the [source file lock](nezha.lock.json), a [separate commitment](transfer-freeze.json) and derived integer tables for [fitting](nezha-early.json.gz) and [evaluation](nezha-later.json.gz). Downloading the original 610 source files is optional. They are available in the pinned [public repository](https://github.com/Tenkey666/Nezha-trace/tree/d8140101fdb4e7dfb60d3ef9f64706f382b68470/rca_data). The source [MIT notice](NEZHA-LICENSE) applies to the original Nezha material.

The feature corpus contains anonymized trace positions, service names, byte costs, fixed baselines and integer timing and log signals. It excludes original log text, trace IDs, pod identities and network addresses. One row is a list of sparse vectors beginning with a service index. See the [feature compiler](../../round2/nezha_features.py) for field order and calculation. Pre-injection observations supply calibration and cannot be deleted in this experiment.
