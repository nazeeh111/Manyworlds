# Reproduce Manyworlds

Use a fresh checkout. Commands are run from the repository root with Python 3.12. The reference platform used CPython 3.12.13, macOS arm64, Apple Clang 21, Torch 2.15.0 on CPU and NumPy 2.5.5. Hardware, scheduling, Python and package versions can affect runtime and floating retraining. The released integer weights and captured observations are the reference for bit-exact replay.

## Three auditor outcomes

No third-party dependencies are needed here. The checker requires the intended budget separately so a receipt for a smaller budget cannot be presented as sufficient.

~~~sh
python3 -m manyworlds diagnose examples/incident.json
python3 -m manyworlds audit examples/incident.json --budget 1
python3 -m manyworlds audit examples/incident.json --budget 2
python3 checker.py weights/joint.json examples/incident.json examples/flip.json --budget 2
python3 -m experiments.incident test-0007 | python3 -m manyworlds audit - --budget 4 --limit 0
python3 -m experiments.incident test-0007 | python3 -m manyworlds audit - --budget 4
~~~

Expect charge, a stability proof through one, then a charge-to-stock reversal. The independent checker reports a valid witness with safe depth one. The last two commands use a different incident. The zero allowance gives unresolved with safe depth three. The default allowance finds a minimum four-trace set. The limit is a count of dynamic-program transition reservations.

To check a new certificate save the two sides separately.

~~~sh
python3 -m experiments.incident test-0202 --out window.json
python3 -m manyworlds audit window.json --budget 2 --out window.proof.json
python3 checker.py weights/joint.json window.json window.proof.json --budget 2
~~~

Quote is stable here, yet the injected charge service makes that a diagnostic failure. The stable answer is useful for testing reporting code.

## Offline validation

~~~sh
python3 verify.py
python3 verify.py --full
python3 -m experiments.freeze
~~~

The first command verifies the freeze, hashes, worked example, archived incident pairing, status accounting and totals. The full option rechecks every raw budget-two proof, all 8,064 downstream decisions and byte charges, and the Collector selection against the recorded IDs. These commands do not invoke a solver or full fresh enumeration. The source and results have all been released. The temporal seal applies to the recorded experiment. Subsequent selection on this public split would need a new test set.

## Fresh enumeration and unit tests

A C++17 compiler named `c++` is needed. Builds go into an ignored local scratch directory. The fresh oracle and batch kernel are separate translation units. Run the following in order.

~~~sh
python3 -m unittest discover -s tests -v
python3 -m experiments.stress --out .work/stress.json
python3 -m experiments.challenge --out .work/runs
python3 -m experiments.challenge --out .work/runs --summary
python3 -m experiments.receipts --out .work/rebuilt checks
python3 -m experiments.compare checks
~~~

The challenge covers all 451,968 worlds. Each per-incident record includes a matrix digest, the full proof, all reversing singletons and pairs, larger-budget checks, costs and counts. A restart verifies the input binding of completed cases. To force fresh execution, use a new output directory. Do not mix partial runs across source revisions. Run `python3 -m experiments.example` after the challenge to regenerate the scalar demonstration. It uses the first correct unique-pair case, independently recomputes every score from raw JSON and recreates the tracked example files.

## Re-score policies without a network

Create a disposable Python environment if needed. Only NumPy is needed for the comparative evaluator and report. The study used version 2.5.5. The published sampler rankings permit a fully offline path once NumPy is present.

~~~sh
python3 -c 'from experiments.receipts import unpack_sage; from pathlib import Path; unpack_sage(Path("results"), Path(".work/runs/unisage"))'
python3 -m experiments.evaluate
python3 -m experiments.receipts --out .work/rebuilt unisage cases
python3 -m experiments.report --receipts .work/rebuilt --out .work/rebuilt
python3 -m experiments.compare cases
~~~

Run this after fresh enumeration so the rebuilt receipts directory also contains the independent checks. Times will vary. The comparison checks choices, truth, byte sizes, labels, search work and stability while excluding timings and derived timing digests. The table in the paper-style [results](results.md) comes from the original receipts, not a rerun with cached timings. To measure the local selection cost for UniSage, rerun its modules below.

## Live UniSage comparison

The comparison is pinned to [Zhu et al.'s release](https://github.com/zhouruixingzhu/UniSage_Sampling/tree/0175dc55bb77606204b09dc751035765b81976eb). Their code is not redistributed. The install command fetches their public source archive and stages only the files named by the hash manifest. Review those files before running code from upstream. This project uses the listed adapter environment, distinct from the authors' original training and data-preparation stack.

~~~sh
python3 -m pip install -r requirements-unisage.txt
python3 -m experiments.unisage --install
python3 -m experiments.unisage --split test --out .work/live-unisage
python3 -m experiments.evaluate --sage .work/live-unisage --out .work/live-cases
~~~

An already downloaded zip may be specified with `--archive PATH` at installation. The recorded run split the work across three processes with `--step 3` and starts 0, 1 and 2. Each process had a separate scratch directory and one numerical thread. A single run above covers the same cases. Each original sample order, fallback flag and duration is available in the compressed receipts. See [adapter details](results.md#what-the-unisage-comparison-covers). The ranking adapter is a serial CLI that changes its own working directory temporarily to isolate upstream file writes.

## Training and rules

~~~sh
python3 -m pip install -r requirements-train.txt
python3 -m experiments.train --out .work/retrained
python3 -m experiments.export --verify
python3 -m experiments.export --out .work/networks.json.gz
python3 -m experiments.derive --out .work/rules
~~~

The trainer reads only the train and development captures, produces all six candidates from scratch and writes three selected tables plus development results. The export command runs the selected fits again and refuses to save if any learned table differs. The verify flag only recompiles the floating parameters, with no training. The deployed table is authoritative if other math libraries or hardware yield slightly different floats.

The [OTLP guide](../otel/README.md) has complete commands for the window adapter and actual Collector run. For independent timing measurements use the following.

~~~sh
python3 -m experiments.cpu --out .work/cpu.json
python3 -m experiments.scale --out .work/scale.json
~~~

## Optional solver, browser and external data

~~~sh
z3 examples/pair.smt2
python3 -m experiments.smt --z3 z3 --out .work/smt.json --example .work/pair.smt2
python3 -m experiments.site --out .work/index.html
node tests/replay.cjs .work/index.html
python3 -m experiments.transfer --out .work/transfer.json
~~~

Z3 should print sat, unsat, sat, unsat for the four example queries. We used [Z3 5.5.0](https://github.com/Z3Prover/z3/releases/tag/z3-5.5.0). Node 24 was used for the browser scoring regression. The JavaScript test independently compares all matrix digests and the full and projected byte totals. The interactive [page](index.html) is self-contained. Opening the published HTTPS version allows the built-in digest check.

The transfer command uses the included derived metrics. To rebuild them from the mirror, supply `--duckdb /path/to/duckdb --features .work/windows.jsonl.gz` with a DuckDB 2.0.1 CLI. The script verifies the named files, runs the [window query](../experiments/transfer.sql) locally and evaluates both candidate sets. This step downloads an archive from GitHub. It has no dependency on the trace comparison or its labels.

## Capturing a genuinely new test

Use a new project directory for a new experiment. Copy the source tree there, omitting generated captures, weights, rule outputs, results and freeze file. In that copy, run the following commands. Keep the protocol and all source code required by the freeze in place.

~~~sh
python3 -m experiments.capture --split train
python3 -m experiments.capture --split dev
python3 -m experiments.train
python3 -m experiments.derive
python3 -m experiments.freeze --create
python3 -m experiments.capture --split test
python3 -m experiments.freeze
python3 -m experiments.validate_data
~~~

Make the new commitment public before the test if an auditable timestamp matters. Capture refuses to overwrite existing split files. Measurements, trace IDs, timings, weights and even the available example windows will differ. The worked example, regression assertions and published result tables are specific to the original evidence. Use new output directories for new study runs.
