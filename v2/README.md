# Manyworlds 2

**One trace is the atomic observation.** Every diagnosis uses a measured set of service spans and linked logs. The model returns integer scores. The auditor returns a minimum-cardinality reversal, a stability certificate through a specified deletion budget, or an unresolved result with its proved depth. The archive optimizer asks which original request bodies must remain for every allowed deletion and every partial restoration.

[Live replay](https://nazeeh111.github.io/Manyworlds/) · [Results](../docs/results-v2.md) · [Reproduction](../docs/reproduce-v2.md) · [Research](../docs/research-v2.md)

## First run

Use Python 3.12 from the repository root.

```sh
python3 -m manyworlds.v2 diagnose v2/examples/incident.json
python3 -m manyworlds.v2 audit v2/examples/incident.json --budget 2
python3 check_v2.py v2/weights/joint.json v2/examples/incident.json v2/examples/proof.json --budget 2
python3 check_archive.py v2/weights/joint.json v2/examples/incident.json v2/examples/receipt.json --budget 2 --minimum
```

[Incident 0200](examples/README.md) has exactly one reversing pair. The minimum archive is six traces and costs 14,604 bytes. The checker reads a receipt against the original observations and intended model. A receipt alone cannot establish that an omitted input was authentic. Verify the model's provenance and the input before trusting any result.

## What to use

| Goal | Starting point |
|---|---|
| Classify a complete incident | [Open weights](weights/README.md) and [trace-local model](../manyworlds/v2/model.py) |
| Find a minimum removal | [Portable auditor](../manyworlds/v2/audit.py), [checker](../check_v2.py) and [argument](../docs/audit-v2.md) |
| Keep the least telemetry under the restoration contract | [Portable selector](../manyworlds/v2/archive.py), [independent receipt checker](../check_archive.py) and [proof](../docs/restore.md) |
| Generate a candidate and lower bound together | [Optional C++17 search](../docs/obstructions.md) |
| Operate on separate OTLP request streams | [OpenTelemetry instructions](otel/README.md) |
| Reproduce training and evaluate on new data | [Data and scope](data/README.md), [training](../round2/train.py) and [protocol](../docs/plan-v2.md) |
| Inspect all failures and timing records | [Evidence index](results/README.md) |
| Test transfer beyond Relay | [Later Nezha days](../docs/transfer-results.md) and [independent feature replay](../round2/tracecheck.py) |

## Python API

```python
import json
from pathlib import Path
from manyworlds.v2.model import Model
from manyworlds.v2.audit import audit
from manyworlds.v2.archive import retain

model = Model.read("v2/weights/joint.json")
incident = json.loads(Path("v2/examples/incident.json").read_bytes())
proof = audit(model, incident, budget=2)
archive, detail = retain(model, incident, budget=2)
print(proof["diagnosis"], proof["status"], proof["certified_through"])
print(detail["bytes"], detail["optimal"], len(archive))
```

Use the recorded service names and instrumentation conventions. The six worker services are fixed. The worker and gateway clock intervals, maximum severity levels, calibration bins, tie priority and paired logs are all part of the decision. Deleting a trace cannot modify any surviving observation. The deployment guarantee says nothing about arbitrary span edits, new service topologies, a changed model or the true cause of the incident.

The forced top-one classifier has no healthy class. Empty input has a deterministic tie and no diagnostic credit. **Unresolved** concerns a proof search that cannot finish under its work limit. It is separate from whether the classifier is correct. A hard byte ceiling can also leave the archive without a certified depth. Read the status and keep the original input when a required guarantee is missing.
