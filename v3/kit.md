# Audit a Manyworlds diagnosis

This kit includes the trained integer model, two real fault-injection examples, the command line, the independent checkers and an OpenTelemetry Collector rule. Run from the directory containing this guide with CPython 3.12 or later. The core uses only the standard library. The examples are self-contained.

[Project](https://github.com/nazeeh111/Manyworlds) · [Try it in a browser](https://nazeeh111.github.io/Manyworlds/v3.html#subsets/paired/0027) · [Results and limitations](../docs/results-v3.md)

## A pair breaks the diagnosis

~~~sh
python3 -BS -m manyworlds.v3 demo
~~~

The demonstration reads a capture from six local worker processes. It independently recomputes the predictions for 48 individual deletions and all 1,128 pairs. It also computes the outcome counts for every possible number of deletions. The original diagnosis is **catalog**. Only traces **18 and 22 together** switch it to **charge**. Removing 11 as well changes it back. The index retains the scores but contains no raw evidence.

The numbered positions count from one. The JSON proof uses trace IDs. Positions are scoped to this exact input order. For the separately downloadable Python application, replace the prefix *python3 -BS -m manyworlds.v3* with *python3 -BS Manyworlds.pyz*. The application embeds the paired model and example for demo. The other commands take the files you specify.

~~~sh
x=v3/paired/example
python3 -BS -m manyworlds.v3 predict "$x/incident.json"
python3 -BS -m manyworlds.v3 predict "$x/incident.json" --drop 18 22
python3 -BS -m manyworlds.v3 predict "$x/incident.json" --drop 11 18 22
python3 -BS -m manyworlds.v3 audit "$x/incident.json" --budget 1
python3 -BS -m manyworlds.v3 audit "$x/incident.json" --budget 2
~~~

A **stable** answer certifies the same supported service through the stated budget. A **flip** includes the smallest number of deletions that change the service or remove all evidence, a witness and the smaller safe budget. An unsupported starting point is **unresolved**. The proof concerns this exact model and evidence. It does not certify that the model diagnosed the right service. Stable mistakes count as failures.

## Check the whole proof

~~~sh
x=v3/paired/example
python3 -BS check_counts.py v3/paired/weights/deployed.json \
  "$x/incident.json" "$x/proof.json" --budget 2 \
  --counts "$x/counts.json" --archive "$x/retained.mw" --cap 19686
python3 -BS -m manyworlds.v3 verify "$x/incident.json" --budget 2 \
  --proof "$x/proof.json" --counts "$x/counts.json" \
  --frame "$x/index.mw" --bytes 945
python3 -BS check_dependence.py v3/paired/weights/deployed.json \
  "$x/incident.json" "$x/dependence.json" --loss 19/100
~~~

The independent checkers import no Manyworlds model code. They need the original ordered capture. Validate model and input provenance independently before trusting their outputs. The archive's trailing checksum detects accidental damage. A writer can replace the data and recompute that checksum. Keep the entire file's SHA-256 separately and pass it as *--expected* for future reads.

The first study used a different weight file. To reproduce the 87-to-87 tie in the other example, run

~~~sh
python3 -BS -m manyworlds.v3 predict v3/examples/0469/index.mw --archive \
  --weights v3/weights/deployed.json --drop 43 44
~~~

## Explore how missing evidence changes the answer

~~~sh
x=v3/paired/example
python3 -BS -m manyworlds.v3 targets "$x/incident.json"
python3 -BS -m manyworlds.v3 spectrum "$x/index.mw" --archive --loss 19/100
python3 -BS -m manyworlds.v3 influence "$x/index.mw" --archive
python3 -BS -m manyworlds.v3 outages "$x/index.mw" --archive \
  --groups "$x/groups.json" --loss 1/10
python3 -BS -m manyworlds.v3 bounds "$x/index.mw" --archive --loss 19/100
python3 -BS -m manyworlds.v3 triage "$x/incident.json"
~~~

* **Targets** gives a smallest removal for every reachable service and for loss of evidence. Null distance means the service cannot win.
* **Spectrum** counts outcomes at each deletion count from zero through the full length. The final outcome is no evidence. Its probabilities assume independent trace loss.
* **Influence** gives exact pivotal counts for a trace among subsets of the other traces. The average weights each possible insertion position equally.
* **Outages** handles overlapping groups of traces. Here six gateway routes and twelve consecutive batches have independent failure risk of 10% each. Group entries are **zero-based** positions. An explicit order makes shortest paths reproducible. Each trace belongs to a route and a batch, so its overall loss probability is 19%.
* **Bounds** gives the least and greatest change probabilities across all joint loss distributions that match individual rates and the complete independent loss-count histogram. See [the proof](../docs/dependence.md).
* **Triage** emits separate empirical decisions on whether to make a call. It assumes a 48-trace input and the gate trained for these weights. Triage is outside the proof.

## Save and recover telemetry

Use new output paths. A budget is a hard maximum in bytes. The archive retains the surviving raw records and enough model-specific information to replay all votes, including votes for omitted traces. Full raw debugging and training on the omitted traces are impossible afterward.

~~~sh
x=v3/paired/example
python3 -BS -m manyworlds.v3 otlp "$x/otlp/traces.jsonl" \
  --logs "$x/otlp/logs.jsonl" --bytes 19686 --out incident.mw
python3 -BS -m manyworlds.v3 predict incident.mw --archive --drop 18 22
python3 -BS -m manyworlds.v3 export incident.mw --archive --out selected
python3 -BS -m manyworlds.v3 retain "$x/incident.json" --gzip \
  --bytes 1800 --out incident.mw.gz
python3 -BS -m manyworlds.v3 verify "$x/incident.json" --budget 2 \
  --proof "$x/proof.json" --frame incident.mw.gz --bytes 1800
~~~

The uncompressed selector maximizes the sum of the chosen utilities using a bounded knapsack. It reports whether optimality was established. The gzip selector tries records in order and measures each proposed file. It makes no optimality claim. Failure to fit even the initial index returns unresolved and writes no file. This test is sufficient to stop that policy. It is not a global impossibility proof for all possible compressed encodings. Keep original data on any failed or incomplete read.

The example file has 98,432 canonical OTLP body bytes. Twenty percent rounded down is 19,686 bytes. The recorded mixed archive uses 19,629 bytes. The ID-and-vote index uses 945 bytes. The separate [Collector guide](../v3/otel/README.md) explains when the log stream can recover a trace the span filter missed.

## When a full list of IDs will not fit

The sparse format keeps positions, active IDs and selected raw observations. An omitted trace that casts no vote becomes a one-byte marker before compression. Its original ID cannot be looked up. Use only when that loss of membership information is acceptable. Given the original, the independent checker can verify the position of each marker.

~~~sh
x=v3/paired/example
python3 -BS -m manyworlds.v3 retain "$x/incident.json" --sparse --bytes 840 --out positions.mws
python3 -BS check_sparse.py v3/paired/weights/deployed.json "$x/incident.json" positions.mws --cap 840
python3 -BS -m manyworlds.v3 predict positions.mws --archive --drop 18 22
~~~

The CLI automatically recognizes compressed inputs. It rejects extra gzip members and decoded files larger than 64 MiB. At 840 bytes the example fits 12 active IDs and 48 positions without raw records on the reference zlib build. Compression decisions can differ across implementations. The actual file must still fit the cap.

To compare the timing rule with the default model, use the original input. A model-specific archive must always be read with its own weights.

~~~sh
python3 -BS -m manyworlds.v3 predict v3/paired/example/incident.json --weights v3/paired/weights/timing-rule.json
~~~
