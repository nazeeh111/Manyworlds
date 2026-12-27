# Manyworlds 2 audit kit

This kit runs one measured incident from the later trial. Use Python 3.12 from the directory containing this file. No installation, network access or ML framework is needed.

```sh
python3 -m manyworlds.v2 diagnose v2/examples/incident.json
python3 -m manyworlds.v2 audit v2/examples/incident.json --budget 2
python3 check_v2.py v2/weights/joint.json v2/examples/incident.json v2/examples/proof.json --budget 2
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json v2/examples/receipt.json --budget 2 --minimum
```

Expect dispatch with 1,355 points. Its smallest reversal removes traces 9 and 25. The independent checker verifies a safe depth of one and a minimum of 14,604 bytes. The original trace and log request bodies weighed 106,518 bytes.

To reproduce the proof yourself with new output paths, run

```sh
python3 -m manyworlds.v2 retain v2/examples/incident.json --out retained.json --receipt price.json
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json price.json --budget 2 --minimum
```

The [example](examples/README.md) explains the score change. [Audit](../docs/audit-v2.md) and [archive](../docs/restore.md) define the claims. Trace and log units are atomic. Stability checks a model decision and cannot prove what physically failed.

[Full experiment, training code and data](https://github.com/nazeeh111/Manyworlds/tree/v2.0.0) · [Browser replay](https://nazeeh111.github.io/Manyworlds/)
