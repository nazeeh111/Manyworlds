"""Build the release from one committed tree and validate both zip manifests."""
import argparse
import hashlib
from pathlib import Path
import posixpath
import re
import subprocess
import zipfile

TAG="v2.0.0"
PAYLOADS={"v2/weights/joint.json":"joint.json","v2/weights/networks.json.gz":"networks.json.gz",
          "v2/weights/transfer.json":"transfer.json","v2/results/policies.csv":"policies.csv",
          "docs/index.html":"Manyworlds-v2.html","v2/results/checks.jsonl.gz":"checks.jsonl.gz"}


def git(*args):
    return subprocess.check_output(["git",*args])


def manifest():
    """Use after staging release files. A per-file check complements the zip digests."""
    tracked=git("ls-files").decode().splitlines()
    names=[]
    for name in tracked:
        if name.startswith(("v2/","web/","tests/","round2/")) or name in (
                "check_v2.py","check_archive.py","checker.py","verify_v2.py","experiments/tracecheck.cpp","experiments/obstructions.cpp",
                "docs/index.html","docs/v1.html","docs/plan-v2.md","docs/restore.md","docs/audit-v2.md",
                "docs/transfer-v2.md","docs/transfer-results.md","docs/results-v2.md","docs/reproduce-v2.md",
                "docs/pair-v2.svg","docs/research-v2.md","docs/obstructions.md"):
            if name!="v2/results/SHA256SUMS":
                names.append(name)
    if any(k not in names for k in PAYLOADS):
        raise ValueError("stage the released datasets and site first")
    sums(Path("v2/results/SHA256SUMS"),[Path(n) for n in sorted(names)],absolute=True)


def sums(output,paths,absolute=False):
    lines=[hashlib.sha256(p.read_bytes()).hexdigest()+"  "+(str(p) if absolute else p.name)+"\n" for p in paths]
    output.write_text("".join(lines))
    print(output,len(lines),"entries",flush=True)


def audit_files(files):
    return {p for p in files if p.startswith(("manyworlds/","v2/examples/","v2/otel/")) or
            p in ("LICENSE","check_v2.py","check_archive.py","checker.py","v2/weights/joint.json",
                  "docs/audit-v2.md","docs/restore.md","v2/kit.md")}


def kit_markdown(path,body,contents,ref):
    """Keep local links usable offline. Point optional research links at the source revision."""
    directory=posixpath.dirname(path)
    dest="" if path=="v2/kit.md" else directory

    def link(match):
        target=match.group(1)
        if target.startswith(("http:","https:","#")):
            return match.group()
        name,sep,anchor=target.partition("#")
        source=posixpath.normpath(posixpath.join(directory,name))
        if source in contents:
            url=posixpath.relpath(source,dest or ".")
        else:
            url="https://github.com/nazeeh111/Manyworlds/blob/"+ref+"/"+source
        return "]("+url+sep+anchor+")"
    return re.sub(r"\]\(([^)]+)\)",link,body.decode()).encode()


def package(folder):
    ref=git("rev-parse","HEAD").decode().strip()
    if git("status","--porcelain","--untracked-files=no"):
        raise ValueError("commit changes to tracked files first")
    files=git("ls-tree","-r","--name-only",ref).decode().splitlines()
    if any(p.startswith((".work/",".venv/",".stackplus-review/","release/")) or
           any(part.startswith(".env") for part in Path(p).parts) for p in files):
        raise ValueError("unexpected private file")
    folder.mkdir(parents=True,exist_ok=False)
    source=folder/("Manyworlds-"+TAG+".zip")
    kit=folder/("Manyworlds-audit-"+TAG+".zip")
    prefix=source.stem+"/"
    source.write_bytes(git("archive","--format=zip","--prefix="+prefix,ref))
    with zipfile.ZipFile(source) as z,zipfile.ZipFile(kit,"x",compression=zipfile.ZIP_DEFLATED) as small:
        members={p.removeprefix(prefix) for p in z.namelist() if not p.endswith("/")}
        if z.testzip() or members!=set(files):
            raise ValueError("distribution and Git tree differ")
        for p,name in PAYLOADS.items():
            obj=z.read(prefix+p)
            if obj!=Path(p).read_bytes():
                raise ValueError("asset differs "+p)
            (folder/name).write_bytes(obj)
        members=audit_files(files)
        for p in sorted(members):
            info=z.getinfo(prefix+p)
            body=z.read(info)
            if p.endswith(".md"):
                body=kit_markdown(p,body,members,ref)
            info.filename=kit.stem+"/"+("README.md" if p=="v2/kit.md" else p)
            small.writestr(info,body)
    with zipfile.ZipFile(kit) as z:
        if z.testzip() or kit.stem+"/README.md" not in z.namelist():
            raise ValueError("corrupt audit kit")
    (folder/"REVISION").write_text(ref+"\n")
    sums(folder/"SHA256SUMS",sorted(folder.iterdir()))
    print(ref,len(files),"source files",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--manifest",action="store_true")
    ap.add_argument("--out",type=Path,default=Path("release")/TAG)
    args=ap.parse_args()
    if args.manifest:
        manifest()
    else:
        package(args.out)
