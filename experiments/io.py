"""IO for immutable local runs."""
import gzip
import hashlib
import json
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, obj):
    p = Path(path)
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(obj,sort_keys=True,allow_nan=False,indent=2)+"\n")


def stream(folder, split):
    folder = Path(folder)
    manifest = read(folder/f"{split}.capture.json")
    raw = folder/f"{split}.jsonl.gz"
    if sha(raw)!=manifest["raw_sha256"]:
        raise ValueError("telemetry digest mismatch")
    with gzip.open(raw,"rb") as f:
        for line in f:
            row = json.loads(line)
            yield row["id"],row["observations"]


def labels(folder, split):
    folder = Path(folder)
    path = folder/f"{split}.labels.json"
    if read(folder/f"{split}.capture.json")["labels_sha256"]!=sha(path):
        raise ValueError("label digest mismatch")
    return read(path)
