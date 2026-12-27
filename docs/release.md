# Manyworlds 1.0.0

[Replay a real deletion](https://nazeeh111.github.io/Manyworlds/v1.html) · [Read the evidence](https://github.com/nazeeh111/Manyworlds/blob/v1.0.0/docs/results.md) · [Reproduce the study](https://github.com/nazeeh111/Manyworlds/blob/v1.0.0/docs/reproduce.md)

**Start with Manyworlds-v1.0.0.zip.** It includes the later capture, weights, CLI, standalone checker, model card, training code, experiments and all paired results. Extract it and run these commands in the extracted folder with Python 3.12.

```sh
python3 -m manyworlds audit examples/incident.json --budget 2
python3 checker.py weights/joint.json examples/incident.json examples/flip.json --budget 2
python3 verify.py
```

In the example every single removal preserves charge. Only traces 9 and 10 together change the diagnosis to stock. Across 384 later fault-injection incidents, the full model got 355 right. Its exact archive kept 20.05% of OTLP body bytes and preserved the winner in 451,968 states. One of the 285 stable diagnoses was wrong and counted as a failure.

## Individual downloads

* **Manyworlds.html** opens the replay without installation. The HTTPS page supports checking the score digest in a secure browser context.
* **joint.json** is the complete integer inference table. **networks.json.gz** contains the float32 parameters for all three fitted model variants.
* **checker.py** verifies proofs with the Python standard library. It expects the model, raw input, proof and intended budget.
* **checks.jsonl.gz** contains the per-incident challenge results. **policies.csv** summarizes all storage strategies.
* **REVISION** identifies the packaged Git commit. **SHA256SUMS** covers the eight uploaded files other than the checksums themselves. To verify all downloads together run `shasum -a 256 -c SHA256SUMS` in their directory.

## Scope

This is a six-service classifier trained on measured local fault injections. The stability claim concerns trace deletions under the fixed model. It cannot validate the physical cause of an incident. A separate external metric-window probe underperformed a simple peak-change rule. The UniSage comparison uses the authors’ sampling modules with a documented input and budgeting adapter. Original source code, generated Relay data and weights are MIT licensed. Third-party notices are in the full archive.
