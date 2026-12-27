"""Build the public assets from one clean Git tree, never from a workspace glob."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import zipfile

ASSETS={"weights/joint.json":"joint.json","weights/networks.json.gz":"networks.json.gz",
        "docs/index.html":"Manyworlds.html","checker.py":"checker.py",
        "results/policies.csv":"policies.csv","results/checks.jsonl.gz":"checks.jsonl.gz"}


def git(*args):
    return subprocess.check_output(["git",*args])


def package(out):
    ref=git("rev-parse","HEAD").decode().strip()
    if git("status","--porcelain","--untracked-files=no"):
        raise ValueError("commit changes to tracked files first")
    out.mkdir(parents=True,exist_ok=False)
    tag="v1.0.0"
    expected=set(git("ls-tree","--name-only","-r",ref).decode().splitlines())
    if any(path.startswith((".work/",".venv/",".stackplus-review/","release/")) or
           any(part.startswith(".env") for part in Path(path).parts) for path in expected):
        raise ValueError("private files in public tree")
    zipname="Manyworlds-"+tag+".zip"
    archive=out/zipname
    prefix="Manyworlds-"+tag+"/"
    archive.write_bytes(git("archive","--format=zip","--prefix="+prefix,ref))
    with zipfile.ZipFile(archive) as f:
        if f.testzip() is not None:
            raise ValueError("corrupt archive")
        members={name.removeprefix(prefix) for name in f.namelist() if not name.endswith("/")}
        if members!=expected:
            raise ValueError("distribution and git tree differ")
        for source,name in ASSETS.items():
            payload=f.read(prefix+source)
            if payload!=Path(source).read_bytes():
                raise ValueError("source changed during packaging")
            (out/name).write_bytes(payload)
    (out/"REVISION").write_text(ref+"\n")
    lines=[hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n" for p in sorted(out.iterdir())]
    (out/"SHA256SUMS").write_text("".join(lines))
    print(ref, len(expected),"tracked files",len(lines),"asset digests",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path("release/v1.0.0"))
    package(ap.parse_args().out)
