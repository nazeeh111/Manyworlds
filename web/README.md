# Interactive replay

The deletion map answers one question. Which traces change the leading service? The default window is the earliest correct case with exactly one pair reversal and no singleton reversal. Use the two selectors or the triangular map to remove one or two observations. The diagonal removes one. In the trace ledger, restore a selected trace before adding another. Switch between Full and Archive to see which individual scores may change. The map always shows the original full-stream decision boundary.

The results view compares both workload halves, individual byte ceilings and the projection-matched ceiling. It uses the per-policy counts and medians from the archived summary.

The stable error shortcut opens the first incident where the diagnosis was wrong and no allowed deletion changed it. The full-stream certificate, matrix digest and recompute action are in the proof view. The digest binds 1,177 vectors of six signed 32-bit little-endian scores, in original / singleton / lexicographic pair order. Only the raw-data checker independently validates input identity.

The [static file](../docs/index.html) contains all 384 windows as compact tuples. A tuple stores a trace ID, route, gateway duration, OTLP bytes, log count, error bits, maximum log severity per service and service durations in nanoseconds. Missing service durations are −1. The capture has one worker span per participating service. The browser implements the same integer model over those fields. Raw OTLP stays in [the capture](../data/test.jsonl.gz). All data and the font are embedded for offline use. SHA-256 recomputation in a browser requires a secure context.

Rebuild and compare all browser score matrices with the native fresh-inference digests from the project root.

```sh
python3 -m experiments.site
node tests/replay.cjs
```

The design uses a dark data terminal with Public Sans and tabular figures. The unique pair is a crossing in a 48-trace map. A blue hairline follows the selected traces. The [Public Sans project](https://github.com/uswds/public-sans) distributes the [font](assets/PublicSans.ttf) under the [SIL Open Font License](assets/OFL.txt). The UI review used [Unslop by Damir Sokolovsky](https://heydamir.design/unslop), CC BY 4.0.
