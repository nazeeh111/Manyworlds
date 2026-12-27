# Manyworlds 2.0.0

[Replay the unique pair](https://nazeeh111.github.io/Manyworlds/#case/0200) · [Try partial restoration](https://nazeeh111.github.io/Manyworlds/#archive/0200) · [Read the results](https://github.com/nazeeh111/Manyworlds/blob/v2.0.0/docs/results-v2.md) · [Reproduce the runs](https://github.com/nazeeh111/Manyworlds/blob/v2.0.0/docs/reproduce-v2.md)

**Start with the audit kit** to check one incident using only Python 3.12. It contains the trained integer model, both checkers, the OTLP example and the evidence behind the reversal. Extract the ZIP, enter its directory and run

```sh
python3 -m manyworlds.v2 audit v2/examples/incident.json --budget 2
python3 check_v2.py v2/weights/joint.json v2/examples/incident.json v2/examples/proof.json --budget 2
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json v2/examples/receipt.json --budget 2 --minimum
```

All 48 single deletions preserve dispatch. Exactly one of 1,128 pairs changes it to stock. The six-trace minimum archive retains 14,604 of 106,518 body bytes. Every partial restoration preserves the full-window decisions through two deletions.

## What changed

* Three evidence channels share one deletion budget. A trained worst-case margin gives the exact auditor a fast first check. It can return unresolved when it cannot finish its search.
* The new archive has an independent minimum-byte proof. The optional C++ search found the same optimal prices in every trial window. Some windows have more than one cheapest archive.
* On 768 fresh local fault injections, v2 got 705 right, versus 679 for v1. Five stable mistakes counted as failures. The guaranteed archive kept 11.54% of input body bytes. All 5,423,616 integer score comparisons matched independent fresh inference.
* Under a 20% ceiling, Manyworlds got 705 right, error-first sampling 524, the UniSage adapter 509 and uniform sampling 402. The capped policy changed 1,229 deletion outcomes. Use the minimum archive when fidelity is required.
* [See a failure caused by a 10% cap](https://nazeeh111.github.io/Manyworlds/#results/mw_10/0250). The live and offline replays compare all 20 policies with the full input and show exactly which traces they retained.
* On 49 later Nezha episodes, the separately fitted readout got 34 right, including 32 stable and correct. Seven stable predictions were wrong. This is a retrospective study on public benchmarks.

The full package contains source, open weights, the held-out trial, per-incident records, proof and timing experiments, both browser replays, data provenance and third-party notices. It includes compact external features and source locks. It does not redistribute upstream log bodies or the UniSage source modules. The original code, Relay captures and weights are MIT licensed.

The diagnostic model is specific to the six-service Relay workload. A proof concerns stability under missing evidence. It does not establish physical root cause or suitability for production.
