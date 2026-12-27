# Release checks for Manyworlds 2

These are engineering checks with independent implementations and an SMT solver. No external reviewer has certified the model. The [pre-collection agreement](../docs/plan-v2.md) defines the primary results. Retrospective checks use the same released artifacts without changing the selected model.

## Could the later cases have entered the fit?

The [public commitment](https://github.com/nazeeh111/Manyworlds/commit/0a47d14ad4945dc6c6e7588902fce150336c55f4) preceded the first new test request. Its 25-file training subset contains no test traces, deployment weights or fitting cache. We exported that subset into a clean directory, rebuilt the corpus, trained 18 candidates, selected by the recorded development rule and compared all five products. The three deployed integer tables, the selected floating-point networks and the full development report matched byte for byte on the original CPU software stack.

To repeat the isolated fit, start in a full Git clone with the [training environment](../docs/reproduce-v2.md#refit-and-verify-the-neural-models) active. Use Bash or Zsh with a new output directory.

~~~sh
set -e
mkdir -p .work
mkdir .work/isolated-fit
git archive 0a47d14ad4945dc6c6e7588902fce150336c55f4 -- \
  data/{train,dev}.{capture.json,jsonl.gz,labels.json} \
  v2/data/{train,dev}.{capture.json,jsonl.gz,labels.json} \
  experiments/{__init__,capture,io,train}.py \
  manyworlds/{__init__,audit,model}.py manyworlds/v2/{__init__,audit,model}.py \
  round2/{__init__,corpus,train}.py | tar -x -C .work/isolated-fit
(
  cd .work/isolated-fit
  export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
  python -B -m round2.corpus
  python -B -m round2.train all
  python -B -m round2.train check
)
for file in joint.json erm.json pooled.json development.json networks.json.gz
do
  cmp ".work/isolated-fit/v2/weights/$file" "v2/weights/$file"
done
~~~

The check is about data dependencies and repeatability. Exact retraining can depend on the machine and numerical libraries. The experiment was run locally with a public commitment. No third party held the test set. Use a fresh commitment and new incidents for the next confirmatory evaluation.

## Could an incorrect certificate pass?

* A separate C++ implementation re-encoded survivors from spans and logs for all 903,936 original, single and pair cases. It agreed on all 5,423,616 service scores. The Python full replay also verified incident and model identity, minimum witnesses, proof depths, byte lower bounds, solver inputs and selections in all 768 windows. All 3,314 solver answers matched expectations in the [solver run](../v2/results/smt.jsonl.gz).
* The [unit tests](../tests) exercise malformed inputs, ties, repeated votes, empty evidence, changed budgets, proof edits, altered records and work limits. With zero fallback states, case 0019 returns unresolved and retains its proof for singles. Under the normal limit it finds a minimum pair.
* Running the selector on the separate OTLP streams for case 0200 emitted exactly the six archived observations after reassembly. The independent checker accepted the 14,604-byte minimum for 1,177 masks. The two command-line checkers require a budget supplied by the caller.
* The browser test loaded all 768 incidents, compared the scores using the published digests and checked all 40,859 recorded failing omissions. It also decoded the 15,360 retained sets and checked the recomputed byte costs, base scores, depths and disagreement counts. The web simulator uses compact fields. Use the raw-data checks to verify the original spans and logs.

## Does stability help when wrong?

Every unsupported or wrong diagnosis earns zero. The [paired failure table](../docs/results-v2.md#which-mistakes-did-retention-make-stable) separates previously stable failures from new ones. A policy that removes useful evidence can increase the number of stable decisions while making debugging harder. In [case 0250](https://nazeeh111.github.io/Manyworlds/#results/mw_10/0250), a correct, reversible charge prediction became a stable stock mistake under the 10% cap.

Search that reuses identical states and an optimized batch with the same bound were essentially tied. The joint loss reduced fallback work relative to accuracy-only training and added one stable error. Neither observation justifies claiming higher diagnostic accuracy from the verification loss. Selection incurs upfront cost. An archive does not reduce the collection cost on first ingestion.

## Does the public interface expose these limitations?

We exercised the hosted replay at desktop and 390-pixel phone widths. The singletons, unique pair, reset, partial restoration, restore-all and both proof buttons agreed with the example. The shifted workload and matched ceilings used the recorded denominators. The comparison view showed 205 changed decisions in both [0333](https://nazeeh111.github.io/Manyworlds/#results/mw_20/0333) and [0384](https://nazeeh111.github.io/Manyworlds/#results/mw_20/0384). Each case started with an incorrect but reversible diagnosis.

Both [external feature tables](../docs/transfer-results.md) also replayed. The 49 later Nezha episodes remain retrospective public data with seven stable errors for the adapted model. A trace-deletion certificate says nothing about a changed service vocabulary, individual field corruption, causal interventions or the absence of a fault.
