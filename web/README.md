# Interactive replay

[Open Manyworlds 2](https://nazeeh111.github.io/Manyworlds/) or inspect the [self-contained file](../docs/index.html). No backend or model download is required. The replay runs the exported integer model locally.

* **Replay** opens the first correct case with exactly one reversing pair and no reversing singleton. Toggle either trace or remove both. The small signed values give the full-stream lead over the strongest rival. The map and its margins always describe the original stream.
* **Archive** starts from the minimum retained set. Bring back any of the other traces. Every winning label through depth two must agree with full evidence, although the other scores can move. The ledger shows the active diagnosis's raw votes, log counts, routes and byte prices. Positions start at one.
* **Proof** recomputes every score from compact fields and checks the score digest. Its second check replays the recorded adverse omissions and solves the price lower bound locally. For the independent feasibility and raw identity checks run [check_archive.py](../check_archive.py) on the original data.
* **Results** compares policies at matched storage ceilings across the four workloads. Use arrow keys and Enter on the incident map to inspect the stored traces, compare scores and recompute all 1,177 labels against full telemetry. Open the full replay for the original evidence. Try [case 0333 at a 20% cap](https://nazeeh111.github.io/Manyworlds/#results/mw_20/0333) or [case 0250 at 10%](https://nazeeh111.github.io/Manyworlds/#results/mw_10/0250).

The static page contains a model, 768 incidents, the archive receipts, score digests, outcome codes and comparisons. Each trace tuple holds its identifier, operation, gateway duration, charged body bytes, log count, failed service bits, peak log levels and worker durations. Missing durations are encoded as −1. The compact schema assumes the one-span-per-worker profile validated in the trial. The raw OTLP input and timing records stay in the repository.

Build and test from the repository root.

```sh
python3 -m round2.site
node tests/lab.cjs
```

The JavaScript test covers the 903,936 original and deleted states, all verified price obstructions and every stored policy outcome. Each selection is a 48-bit mask of retained positions. Bit zero represents trace 01. The test decodes all 15,360 selections and recomputes their costs, scores, reversal depths and disagreement counts. The browser digest check needs Web Crypto, available on HTTPS. Direct links use [case](https://nazeeh111.github.io/Manyworlds/#case/0200), [archive](https://nazeeh111.github.io/Manyworlds/#archive/0200), [proof](https://nazeeh111.github.io/Manyworlds/#proof/0200) and [results](https://nazeeh111.github.io/Manyworlds/#results). Legacy test links continue to open the original replay.

## Version 1 replay

The deletion map answers one question. Which traces change the leading service? The default window is the earliest correct case with exactly one pair reversal and no singleton reversal. Use the two selectors or the triangular map to remove one or two observations. The diagonal removes one. In the trace ledger, restore a selected trace before adding another. Switch between Full and Archive to see which individual scores may change. The map always shows the original full-stream decision boundary.

The results view compares both workload halves, individual byte ceilings and the projection-matched ceiling. It uses the per-policy counts and medians from the archived summary.

The stable error shortcut opens the first incident where the diagnosis was wrong and no allowed deletion changed it. The full-stream certificate, matrix digest and recompute action are in the proof view. The digest binds 1,177 vectors of six signed 32-bit little-endian scores, in original / singleton / lexicographic pair order. Only the raw-data checker independently validates input identity.

The [static file](../docs/v1.html) contains all 384 windows as compact tuples. A tuple stores a trace ID, route, gateway duration, OTLP bytes, log count, error bits, maximum log severity per service and service durations in nanoseconds. Missing service durations are −1. The capture has one worker span per participating service. The browser implements the same integer model over those fields. Raw OTLP stays in [the capture](../data/test.jsonl.gz). All data and the font are embedded for offline use. SHA-256 recomputation in a browser requires a secure context.

Rebuild and compare all browser score matrices with the native fresh-inference digests from the project root.

```sh
python3 -m experiments.site
node tests/replay.cjs
```

The design uses a dark data terminal with Public Sans and tabular figures. The unique pair is a crossing in a 48-trace map. A blue hairline follows the selected traces. The [Public Sans project](https://github.com/uswds/public-sans) distributes the [font](assets/PublicSans.ttf) under the [SIL Open Font License](assets/OFL.txt). The UI review used [Unslop by Damir Sokolovsky](https://heydamir.design/unslop), CC BY 4.0.
