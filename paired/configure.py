"""Emit and verify the model-derived local file Collector pipeline."""
import argparse
from pathlib import Path
from experiments.io import write,read
from manyworlds.model import require
from manyworlds.v3 import Model
from manyworlds.v3.collector import condition,rule
from .trial import WEIGHTS

FOLDER=Path("v3/otel")
CFG=FOLDER/"collector.yaml"
PROFILE=FOLDER/"rule.json"

TEMPLATE="""# Generated with python -m paired.configure. Keep the original spool until
# the independent log union and trace ID check have finished. File replay only.
receivers:
  otlp_json_file/traces:
    include: [./traces.jsonl]
    start_at: beginning
  otlp_json_file/logs:
    include: [./logs.jsonl]
    start_at: beginning
processors:
  tail_sampling/possible_vote:
    decision_wait: 1s
    num_traces: 50000
    expected_new_traces_per_sec: 2000
    policies:
      - name: any-span-error
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: possible-timing-vote
        type: ottl_condition
        ottl_condition:
          error_mode: propagate
          span:
@SPANS@
exporters:
  file/selected:
    path: ./selected.jsonl
    flush_interval: 250ms
  file/logs:
    path: ./staged-logs.jsonl
    flush_interval: 250ms
service:
  telemetry:
    metrics:
      level: none
  pipelines:
    traces:
      receivers: [otlp_json_file/traces]
      processors: [tail_sampling/possible_vote]
      exporters: [file/selected]
    logs:
      receivers: [otlp_json_file/logs]
      exporters: [file/logs]
"""


def compile_rule(weights=WEIGHTS):
    spec=rule(Model.read(weights))
    return spec,TEMPLATE.replace("@SPANS@",condition(spec))


def check_config():
    spec,yaml=compile_rule()
    require(read(PROFILE)==spec and CFG.read_text()==yaml,"outdated Collector policy")
    return spec


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    if not a.check:
        FOLDER.mkdir(exist_ok=True,parents=True)
        require(not CFG.exists() and not PROFILE.exists(),"choose a new configuration directory")
        spec,yaml=compile_rule()
        write(PROFILE,spec)
        CFG.write_text(yaml)
    print(check_config())
