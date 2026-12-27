# Reproduce Manyworlds 2

Run commands from the repository root. The reference interpreter was CPython 3.12 on macOS arm64. The diagnostic model, selector and standalone checkers need no third-party packages. The full experiment adds a C++17 compiler, PyTorch, the pinned UniSage modules, OpenTelemetry Collector Contrib, Z3 and Node.js. Timing results depend on hardware and load.

## Fast checks from a clean checkout

```sh
git clone https://github.com/nazeeh111/Manyworlds.git
cd Manyworlds
python3 verify_v2.py
python3 -m unittest discover -v
python3 -m manyworlds.v2 audit v2/examples/incident.json --budget 2
python3 check_v2.py v2/weights/joint.json v2/examples/incident.json v2/examples/proof.json --budget 2
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json v2/examples/receipt.json --budget 2 --minimum
```

The quick verifier checks the published files, the temporal seals, the example, all reported counts and selector ceilings, and the recorded trial and solver logs. It can detect an inconsistency between the report and the logs. It does not run an SMT solver or recreate all raw scores. Use `python3 verify_v2.py --full` to independently recheck the raw observations, original witnesses, byte lower bounds, archive membership, solver input hashes and both external feature tables. For a sharded check, use `--step N --start I` with I from 0 through N − 1. Run every shard. The slower full verifier still uses only the Python standard library.

The [walkthrough](../v2/examples/README.md) explains the four decisive scores. To examine another incident, use one unused directory per extraction.

```sh
python3 -m round2.incident test-0019 .work/case19
python3 -m manyworlds.v2 audit .work/case19/incident.json --budget 2 --limit 0
python3 -m manyworlds.v2 audit .work/case19/incident.json --budget 2
python3 -m round2.incident test-0390 .work/case390
python3 -m manyworlds.v2 audit .work/case390/incident.json --budget 2
```

With no fallback work, case 0019 is unresolved beyond depth one. With ordinary limits it has a two-trace reversal. Case 0390 stays on quote even though the generator injected dispatch. These examples exercise all three audit outcomes. The independent checker requires an explicit budget. It may fail with an unresolved check if its own enumeration limit is too small. The diagnostic budget can exceed two. The minimum-byte optimizer supports zero, one or two deletions.

## Recheck the prospective trial

The [public seal](https://github.com/nazeeh111/Manyworlds/commit/0a47d14ad4945dc6c6e7588902fce150336c55f4) was read back before [the new telemetry](https://github.com/nazeeh111/Manyworlds/commit/78e7dcc97e45b33f9f662f0710b68df838213722) was captured. Keep those files unchanged. A repeat measurement on a new server will produce different times and IDs.

```sh
python3 -m round2.freeze
python3 -m round2.validate --out .work/replica/validation.json
python3 -m round2.stress --out .work/replica/stress.json
python3 -m round2.challenge --out .work/replica
python3 -m round2.smt --out .work/replica --z3 z3
python3 -m round2.example --run .work/replica --out .work/rebuilt-example
```

The compiler is invoked by `experiments/native.py`. Generated libraries go under `.work/native`. The independent C++ reference checks every mask from the original spans and logs, and repeats inference on the archived observations. The challenge writes one checkpoint per window and does not read fault labels. Z3 5.5.0 was used for the supplemental solver queries. A timeout, error or unexpected verdict aborts that step. The logs record solver versions, so use the same binary throughout a run.

## Refit and verify the neural models

Use a separate virtual environment. Exact floating-point retraining can depend on the runtime, build and hardware. The released integer weights are authoritative. The corpus cache is disposable and bound to source files and the original training and development inputs.

```sh
python3 -m venv .work/train-env
. .work/train-env/bin/activate
python -m pip install -r requirements-train.txt
python -m round2.corpus
python -m round2.train check
python -m round2.train all --out .work/new-fit --dest .work/new-weights
python -m round2.derive --weights .work/new-weights/joint.json --out .work/new-rule
python -m round2.fit_transfer --out .work/new-weights/transfer.json
deactivate
```

The check mode reconstructs all 4,609 entries of every published Relay table from the selected float32 networks. Training comprises three seeds, two ranks and three recipes. To compare deployments, compare `votes`, `cuts_ns`, `rank` and `channels` or run `cmp` on the JSON files under identical runtimes. The external readout fits only earlier Nezha features. The [isolated refit](../reviews/v2-release.md#could-the-later-cases-have-entered-the-fit) uses only 25 files from the pre-test commit and compares all five products byte for byte.

## Replay the Collector and UniSage

Use the [Collector Contrib distribution](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0) and a fresh sampler environment. The adapter fetches Python source from the pinned revision, checks the listed hashes, and uses only those files. Review [the adapter](../experiments/unisage.py) before running external code. Each sampler writes scratch output under `.work`.

```sh
python3 -m round2.collector /path/to/otelcol-contrib --out .work/replica --dest .work/replica/collector.json
python3 -m venv .work/sampler-env
. .work/sampler-env/bin/activate
python -m pip install -r requirements-unisage.txt
python -m experiments.unisage --install
python -m round2.unisage --out .work/replica/sage
deactivate
python3 -m round2.evaluate --out .work/replica
python3 -m round2.records all --run .work/replica --out .work/replica
python3 -m round2.report --out .work/replica
```

The full report requires all four checkpoint groups, the Collector receipt and the validation report. Do not mix experiments from different commits. For parallel UniSage, run independent commands with `--step 4` and `--start 0`, `1`, `2` and `3`. Each processes a disjoint allocation and retains a setup time. The comparison measures processing of a completed incident. It adapts the published pipeline to fixed log templates, no metric source and trace-atomic byte quotas. Detailed scope is in [the protocol](plan-v2.md). Run the timed evaluator separately once all orders are complete. Compare integer counts and decisions, as timings will vary.

## Independent policy replay

Use this additional check to evaluate what each saved selection did to the diagnosis. It needs a C++17 compiler and Python 3.12. It runs offline from the shipped OTLP captures, integer weights and per-incident records.

~~~sh
python3 -m round2.policy_check --out .work/policy-check.json
cmp .work/policy-check.json v2/results/policy-check.json
~~~

The separate raw-data implementation encodes every surviving observation for each distinct deletion on each retained input. Multiple original deletions can leave the same input after sampling. The checker takes their intersection with the retained trace positions, then compares every service score with the optimized batch. It also recomputes costs, supported diagnoses, reversal depths, stable failures and how often labels changed. A discrepancy stops the run. The quick verifier independently counts the outcomes from the logs.

This test checks all 20 saved policies, including the retained traces chosen with the UniSage adapter. To regenerate those selections from the saved orders, use the full verifier. To fit thresholds or recompute the orders from upstream code, follow the training and sampler instructions above.

## Check verification costs and simple controls

Wall time on a shared host includes time when the process was descheduled. The two supplemental commands use thread CPU time and the same saved incidents. The first rotates the order of all five native methods across five rounds. The second reruns the actual sampler and every selected policy on 24 evenly spaced incidents and checks the rankings against the recorded run.

```sh
python3 -m round2.cpu --out .work/cpu.json
python3 -m round2.controls --out .work/controls.json
cmp .work/controls.json v2/results/controls.json
. .work/sampler-env/bin/activate
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python -m round2.selection_cpu --out .work/selection-cpu.json
deactivate
```

For the independent [native archive experiment](obstructions.md), run the following from the same checkout. The output includes per-incident CPU measurements, so compare the minimum prices, counts and verification results. Timings will vary.

```sh
python3 -m round2.obstruction_test
python3 -m round2.obstructions --compare --out .work/native-prices.json
```

## Reconstruct the external study

The published derived tables suffice for the following checks.

```sh
python3 -m round2.lock_transfer
python3 -m round2.transfer early --out .work/external-early.json
python3 -m round2.transfer later --out .work/external-later.json
python3 -m round2.tracecheck --out .work/external-check.json
cmp .work/external-later.json v2/results/nezha-later.json
cmp .work/external-check.json v2/results/nezha-check.json
```

For a reconstruction from upstream inputs, allow about 3 GB of source data plus intermediates, use curl and run the following. The importer requests 610 pinned files and rejects a digest mismatch. Use a new output folder if the reconstruction code has changed.

```sh
python3 -m round2.nezha_source early --download
python3 -m round2.nezha_source later --download
python3 -m round2.nezha_features early --out .work/features
python3 -m round2.nezha_features later --out .work/features
```

Compare decompressed feature tables if the gzip runtime differs. This retrospective experiment uses the timing convention and eligible observations in [the second protocol](transfer-v2.md).

## Browser and release

Rebuild the self-contained static lab and test all 768 browser score digests and every byte obstruction. The live release uses the repository’s GitHub Pages site.

```sh
python3 -m round2.site --out .work/Manyworlds.html
node tests/lab.cjs .work/Manyworlds.html
python3 -m round2.package --out .work/fresh-bundle
```

The package command reads the committed Git tree. The smaller kit includes the CLI, both checkers, joint weights, a complete OTLP incident, proofs and rules. The full archive also contains the v1 release experiments. Use the [v1 guide](reproduce.md) to reproduce those results.
