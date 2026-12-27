# One reversal out of 1,128 pairs

The workload injected extra computation into **charge** on requests 8, 9 and 10 of [test-0017](incident.json). The model received only the resulting OTLP observations. Each observation includes a gateway trace, service spans and linked logs. Positions here and in [worlds.csv](worlds.csv) start at one. The capture manifest and machine-readable masks use zero-based indices.

| Omitted observations | Charge | Stock | Charge minus stock | Diagnosis |
|---|---:|---:|---:|---|
| None | 1,296 | 434 | 862 | charge |
| 9 | 850 | 434 | 416 | charge |
| 10 | 864 | 434 | 430 | charge |
| 9 and 10 | 418 | 434 | −16 | stock |

Stock is the strongest rival. The other four services score 382 or less in all four states. Even after deleting the strongest single observation, charge scores at least 850. Since deleting evidence cannot increase another service's score, **every single deletion is safe**. The [pair witness](flip.json) reaches the opposite answer. The [fresh replay](worlds.csv) establishes uniqueness through two deletions. This example needs no claim of a nonlinear causal interaction. Two losses together cross a decision boundary.

| Position | Trace ID |
|---:|---|
| 9 | `5a5990151830e0bacc9c9b9ffd903517` |
| 10 | `107ff7740bd1b7b82959e4b0c39d9dac` |

Run from the repository root with Python 3.12. No package installation is necessary.

```sh
python3 -m manyworlds diagnose examples/incident.json
python3 -m manyworlds audit examples/incident.json --budget 2
python3 checker.py weights/joint.json examples/incident.json examples/stable.json --budget 1
python3 checker.py weights/joint.json examples/incident.json examples/flip.json --budget 2
python3 -m manyworlds audit examples/retained.json --budget 2
```

The [archive](retained.json) has six traces and 13,088 bytes of uncompressed OTLP request bodies. The [full incident](incident.json) has 48 traces and 104,669 bytes. Pretty-printing and the JSON wrapper on disk are excluded for both. Charge and stock can still win under a two-trace deletion. The policy keeps their relevant evidence and all linked logs. The archived input has its own digest and needs its own certificate. Some losing service scores change. Its winner matches the full input for each of the 1,177 possible masks, including the empty mask.

The [metadata](example.json) records the selection, score matrix digest and intervention positions. [The selection rule](../docs/plan.md) was fixed before these incidents existed. [The example generator](../experiments/example.py) compares an independent Python pass with the separate native fresh-inference implementation.
