# Reproduce Manyworlds 3

Run from the top of the [v3.0.0 source tree](https://github.com/nazeeh111/Manyworlds/tree/v3.0.0). The application and independent Python checkers require CPython 3.12 or later and only the standard library. The runs used CPython 3.12 on macOS arm64. The same repository contains previous versions because they supply real training records, model controls and the pre-existing verification chain.

## 1. Check an example or the whole release

~~~sh
python3 -BS -m manyworlds.v3 demo
python3 -BS verify_v3.py
~~~

The demo runs independently from the saved score CSV. It loads the actual 48-trace input and checks all 48 single deletions and 1,128 pairs. The release verifier checks the manifest, three chronology locks, the outage addendum, per-incident receipt consistency, full aggregation, published CSV cells, both case studies, both probability certificates and the derived Collector rule. Matching the stored receipts is less work than re-running the experiments. The [portable kit](../v3/kit.md) describes inputs and commands.

Use a C++17 compiler for the full raw replay. Native libraries are compiled locally in an ignored working directory. Start from an empty working directory inside a fresh checkout to avoid reusing any previous compiled library.

~~~sh
python3 -BS -m unittest discover -v
python3 -BS verify_v3.py --full
python3 -BS -m round3.accelerate stress
node tests/all-orders.cjs
~~~

The default full replay compares the independent raw C++ scorer with the batched engine on every deletion mask and survivor mask of size zero, one or two. It recomputes the all-size counts, re-creates the first two studies' solver inputs, verifies the replication's overlapping group assignments and extremal mixtures, and repeats the four-table direct-cost comparison. It does not reinstall UniSage, re-execute Z3, re-fit networks, or launch a Collector. Those steps are below. The independent reference converts JSON fields into typed columns once, then rereads every surviving span and log and recalculates its vote for each mask. It never reuses an encoded vote across masks.

For a short test run, use a shard. A step of 32 requires every start from 0 through 31 for complete coverage. Each invocation checks release files first. Use the names *first*, *paired*, *economy* or *all*. The native cache is simplest to initialize with a single invocation before running shards concurrently.

~~~sh
python3 -BS verify_v3.py --full --study paired --start 0 --step 32
~~~

The self-contained [browser page](v3.html) needs no web server. The JavaScript test uses Node.js 24 for the recorded reproduction. To rebuild from the recorded traces and compare the page byte for byte, use

~~~sh
python3 -BS -m lab.build --out .work/v3-rebuilt.html
node tests/all-orders.cjs .work/v3-rebuilt.html
cmp docs/v3.html .work/v3-rebuilt.html
~~~

## 2. Check the proofs and commitments

The Lean files use the standard library with Lean 4.36.0. No mathlib is required. The final commands print each theorem's axioms. The proofs concern the abstract score model, per-channel lower bounds and attainment from a feasible mixture and matching price bound. They leave code generation, parser correctness and record provenance as separate checks.

~~~sh
lean formal/TwoSurvivors.lean
lean formal/Minimum.lean
lean formal/Dependence.lean
python3 -BS -m round3.freeze
python3 -BS -m paired.freeze
python3 -BS -m economy.freeze
shasum -a 256 -c v3/paired/group-files.sha256
~~~

The [first study](plan-v3.md), [replication](paired-plan.md), [group test](group-plan.md) and [state-cost study](economy-plan.md) specify the rules. The [amendment](v3-amendment.md) preserves failed work-limit checks. The following steps check the raw inputs, trace histories and assignment schedules. No collection is needed to reproduce a published result.

~~~sh
mkdir -p .work/repro
python3 -BS -m round3.validate cal --out .work/repro/cal.json
python3 -BS -m round3.validate test --out .work/repro/first.json
python3 -BS -c 'from paired.acquire import validate; from experiments.io import read; assert validate()==read("v3/paired/data/validation.json")'
python3 -BS -c 'from economy.capture import validate; from experiments.io import read; assert validate()==read("v3/economy/data/validation.json")'
~~~

To exercise the workers on new requests without overwriting a capture, the separate integration modes use disjoint seeds. Fresh timings and IDs will differ. These are local fault-injection processes communicating through private pipes. They do not send traces to any service.

~~~sh
python3 -BS -m paired.acquire --smoke --out .work/repro/pilot
python3 -BS -m economy.capture --smoke .work/repro/weak-pilot
python3 -BS -m economy.trial run --smoke .work/repro/weak-pilot --root .work/repro/weak-results
~~~

## 3. Reproduce the trained weights

The [training requirements](../requirements-train.txt) pin the model runtime. Create a new virtual environment. Use **python** from it for steps with third-party dependencies. The direct integer trainer uses only the standard library and a C++17 compiler. Avoid adding site packages to the inference commands.

~~~sh
python3.12 -m venv .work/train
. .work/train/bin/activate
python -m pip install -r requirements-train.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python -m round3.train check
python -m round3.refine check
python -m paired.learn check
~~~

These checks reconstruct all the named vote tables from the saved parameters. The first deployed table was converted from the [v2 model](../v2/weights/joint.json) and the losing ensembles are retained. To reproduce that teacher as well, follow the [v2 training instructions](reproduce-v2.md). From a clean checkout, the next commands refit all 33 initial and 24 paired networks, then the integer tables. Give each run an empty destination. Use exact file comparisons on the reference platform. Other PyTorch versions, host backends or arithmetic modes may alter floating parameters, so compare the deployed integer votes separately when diagnosing differences.

~~~sh
python -m round3.train all --out .work/refit/scratch --dest .work/refit/first
python -m round3.refine all --out .work/refit/residual --dest .work/refit/first
cmp v3/weights/deployed.json .work/refit/first/deployed.json
python -m round3.calibrate --out .work/refit/first/gate.json
cmp v3/weights/gate.json .work/refit/first/gate.json
python -m paired.learn all --out .work/refit/paired-parts --dest .work/refit/paired
cmp v3/paired/weights/deployed.json .work/refit/paired/deployed.json
python -m paired.gates --out .work/refit/paired/gate.json
cmp v3/paired/weights/gate.json .work/refit/paired/gate.json
python -BS -m economy.learn --out .work/refit/pricing
cmp v3/economy/weights/state.json .work/refit/pricing/state.json
cmp v3/economy/weights/accuracy.json .work/refit/pricing/accuracy.json
deactivate
~~~

Gate fitting reads the released deployment after the comparison above. The first stage uses the 1,200 training windows and 432 development windows from the earlier releases. Gate fitting uses the 192 calibration triplets. Only the second model is trained on the first study's test triplets. The third uses the previous two cohorts for both fitting and development. No study's test inputs enter its own selection.

## 4. Regenerate experiment records

Use [Collector Contrib 0.167.0](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0) and [Z3 5.5.0](https://github.com/Z3Prover/z3/releases/tag/z3-5.5.0). Supply executable paths. The installed UniSage adapter uses the [upstream pin](../experiments/unisage.lock.json) and verifies source digests before use. Review external code before running it. Direct installation fetches the pinned source archive. To use an already downloaded ZIP, add *--archive PATH* to the install command.

~~~sh
python3.12 -m venv .work/sampling
. .work/sampling/bin/activate
python -m pip install -r requirements-unisage.txt
python -m experiments.unisage --install
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export COLLECTOR="$(command -v otelcol-contrib)"
export SOLVER="$(command -v z3)"
"$COLLECTOR" --version
"$SOLVER" --version
~~~

Commands below put checkpoints in new, private directories. Many scripts resume only when signatures match. Do not mix signatures from different experiments. Sampling is the slowest step. To shard an eligible command, use matching *--step N* and *--start j* for every integer j in the range 0 to N minus one. Wait until every checkpoint exists before aggregating.

### Matched executions

~~~sh
A=.work/repro/first-run
B=.work/repro/first-results
python -BS -m round3.supplement --out "$A"
python -BS -m round3.solver --out "$A" --z3 "$SOLVER"
python -BS -m round3.intervention --out "$A/interventions.json"
python -m round3.samplers sage --out "$A"
python -BS -m round3.samplers collector --binary "$COLLECTOR" --out "$A"
python -BS -m round3.retention --out "$A"
python -BS -m round3.report --run "$A" --out "$B"
python -BS -m round3.accelerate first --out "$A"
python -BS -m round3.external --cache .work/repro/external --out "$B/external.json"
~~~

The first original procedural checker stops at its work limit. The supplement executes it on every case and records those limits along with a second independent calculation. The external probe uses the released [derived Nezha feature tables](transfer-v2.md). Only the earlier conversion was evaluated there.

### Replication and correlated loss

~~~sh
A=.work/repro/paired-run
B=.work/repro/paired-results
python -BS -m paired.trial diagnosis --out "$A"
python -m paired.trial retention --out "$A"
python -BS -m paired.outages --out "$A"
python -BS -m round3.accelerate paired --out "$A"
python -BS -m paired.confirm solver "$SOLVER" --out "$A"
python -BS -m paired.confirm collector "$COLLECTOR" --out "$A"
python -BS -m paired.replay --run "$A" --out "$A/replay"
python -BS -m paired.report --run "$A" --out "$B"
python -BS -m paired.risks run --run "$A"
python -BS -m paired.risks summarize --run "$A" --dest "$B"
python -BS -m paired.risks verify --dest "$B"
~~~

The measurement programs below use real Collector file output. They measure canonical JSON first, then alternative encodings and new hard caps. A fresh machine may have different gzip output. Keep the same zlib build throughout the wire experiments. Every size and selection is recomputed against that run's own bytes.

~~~sh
S=.work/repro/wire-spool
python -BS -m paired.transcode "$COLLECTOR" --out "$S"
python -BS -m paired.wire --staging "$S" --run "$A" --original "$B" --dest "$B"
python -BS -m paired.caps --staging "$S" --run "$A" --original "$B" --out "$B"
python -BS -m paired.sparse --source "$B" --run "$A" --out "$B"
deactivate
~~~

The [Collector guide](../v3/otel/README.md) shows how to exercise the rule on just one input. The [risk method](dependence.md) explains how the primal and dual certificates are checked.

### Direct verifier-cost study

~~~sh
python3 -BS -m economy.trial run --root .work/repro/direct
python3 -BS -m economy.trial report --root .work/repro/direct --dest .work/repro/direct-results
~~~

Compare diagnoses, counts, proofs and integer work. Exact duration fields and all digests containing measured times will change. The full replay checks scientific outputs separately from execution times. A rerun on the released captures is a regression test. A new confirmatory claim needs fresh data and a new public precommitment.

## 5. Rebuild the paper and distribution

The report takes values from published records. The renderer checks text width and page boundaries. Use ReportLab 4.4.10. The paper build and packaging commands do not require the model training environment.

~~~sh
python3 -m pip install reportlab==4.4.10
python3 paper/render.py --out .work/repro/report.pdf
python3 -BS -m round3.package --out .work/repro/downloads
python3 -BS -m round3.consumer .work/repro/downloads .work/repro/consumer "$(git rev-parse HEAD)"
~~~

The last two commands require a clean Git checkout at the release commit. They create new directories and refuse existing output directories. The consumer compares all files to the distribution digests, extracts both ZIPs, runs the independent checkers outside the repository and replays the standalone Python application. The release ships a full source archive, a small audit kit, the offline browser view, a Python zip application, the report and separate downloads for weights and tables.
