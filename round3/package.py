"""Produce offline release files from a single committed Git tree."""
import argparse
from hashlib import sha256
from pathlib import Path
import posixpath
import re
import subprocess
import zipfile

from manyworlds.model import require
from round2.package import git,sums

TAG="v3.0.0"
PAYLOADS={"v3/paired/weights/timing-rule.json":"timing-rule.json",
          "v3/paired/weights/deployed.json":"deployed.json","v3/paired/weights/gate.json":"gate.json",
          "v3/paired/weights/candidates.json.gz":"network-weights.json.gz",
          "v3/results/policies.csv":"first-policies.csv","v3/paired/results/policies.csv":"replication-policies.csv",
          "v3/paired/results/wire.csv":"compressed-costs.csv","v3/paired/results/dependence.jsonl.gz":"dependence.jsonl.gz",
          "docs/v3.html":"Manyworlds-3.html","output/pdf/Manyworlds-3.pdf":"Manyworlds-3.pdf"}
MANIFEST=Path("v3/SHA256SUMS")
CHECKERS={"checker.py","check_v2.py","check_v3.py","check_counts.py","check_dependence.py","check_sparse.py"}
EXAMPLES=("v3/paired/example/","v3/examples/0469/")
APP="Manyworlds.pyz"
ARCHIVE="Manyworlds-"+TAG
KIT="Manyworlds-audit-"+TAG
ENTRY=b"from manyworlds.v3.__main__ import main\nmain()\n"


def files(ref=None):
    entries=git("ls-tree","-r","--name-only",ref) if ref else git("ls-files")
    names=set(entries.decode().splitlines())
    require(set(PAYLOADS)<=names and "verify_v3.py" in names,"missing release files")
    for s in names:
        require(not s.startswith((".work/",".venv/",".stackplus-review/","release/")) and
                ".." not in Path(s).parts and not any(t.startswith(".env") for t in Path(s).parts),"unsafe path")
    return names


def manifest():
    names=files()-{str(MANIFEST)}
    sums(MANIFEST,[Path(k) for k in sorted(names)],absolute=True)


def kit_docs(path,text,selected,ref):
    """Make links useful both offline and for the pinned online references."""
    base=posixpath.dirname(path)
    directory="." if path=="v3/kit.md" else base
    def link(match):
        token=match.group(1)
        if token.startswith(("http:","https:","#")):
            return match.group()
        target,sep,anchor=token.partition("#")
        resolved=posixpath.normpath(posixpath.join(base,target))
        if resolved in selected:
            actual="README.md" if resolved=="v3/kit.md" else resolved
            url=posixpath.relpath(actual,directory)
        else:
            url="https://github.com/nazeeh111/Manyworlds/blob/"+ref+"/"+resolved
        return "]("+url+sep+anchor+")"
    return re.sub(r"\]\(([^)]+)\)",link,text.decode()).encode()


def add(z,path,content):
    info=zipfile.ZipInfo(path,(2026,12,28,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED
    info.external_attr=0o100644<<16
    z.writestr(info,content)


def make_app(output,get,names):
    with zipfile.ZipFile(output,"x") as a:
        add(a,"__main__.py",ENTRY)
        add(a,"LICENSE",get("LICENSE"))
        for name in sorted(names):
            if name in CHECKERS or name.startswith("manyworlds/") and name.endswith(".py"):
                add(a,name,get(name))
        for f in ("v3/paired/example/incident.json","v3/paired/weights/deployed.json","v3/paired/weights/gate.json"):
            add(a,"manyworlds/v3/trained/"+Path(f).name,get(f))


def make_kit(output,get,names,ref):
    selected={p for p in names if p.startswith((*EXAMPLES,"manyworlds/","v3/otel/")) or
              p in CHECKERS|{"LICENSE","v3/kit.md","v3/paired/weights/deployed.json","v3/paired/weights/gate.json",
                              "v3/weights/deployed.json","v3/weights/gate.json","docs/dependence.md",
                              "v3/paired/weights/timing-rule.json","v3/economy/weights/state.json","v3/economy/weights/accuracy.json",
                              "docs/all-subsets.md","formal/Dependence.lean","formal/TwoSurvivors.lean","formal/Minimum.lean"}}
    payload={}
    for name in sorted(selected):
        body=get(name)
        if name.endswith(".md"):
            body=kit_docs(name,body,selected,ref)
        key="README.md" if name=="v3/kit.md" else name
        payload[key]=body
    payload["REVISION"]=(ref+"\n").encode()
    payload["SHA256SUMS"]="".join(sha256(v).hexdigest()+"  "+k+"\n" for k,v in sorted(payload.items())).encode()
    with zipfile.ZipFile(output,"x") as a:
        for k,v in sorted(payload.items()):
            add(a,KIT+"/"+k,v)


def package(folder):
    ref=git("rev-parse","HEAD").decode().strip()
    require(not git("status","--porcelain","--untracked-files=no"),"commit tracked changes first")
    names=files(ref)
    require(str(MANIFEST) in names,"manifest missing")
    from verify_v3 import manifest as check
    require(check(MANIFEST)==names-{str(MANIFEST)},"tree differs from release hashes")
    folder.mkdir(parents=True,exist_ok=False)
    source=folder/(ARCHIVE+".zip")
    subprocess.run(["git","archive","--format=zip","--prefix="+ARCHIVE+"/","--output="+str(source),ref],check=True)
    with zipfile.ZipFile(source) as src:
        require(src.testzip() is None and {n.removeprefix(ARCHIVE+"/") for n in src.namelist()
                if not n.endswith("/")}==names,"source contents")
        def get(p):
            return src.read(ARCHIVE+"/"+p)
        for p,name in PAYLOADS.items():
            value=get(p)
            require(value==Path(p).read_bytes(),"outdated payload "+p)
            (folder/name).write_bytes(value)
        make_app(folder/APP,get,names)
        make_kit(folder/(KIT+".zip"),get,names,ref)
    for k in (APP,KIT+".zip"):
        with zipfile.ZipFile(folder/k) as z:
            require(z.testzip() is None,"corrupt "+k)
    (folder/"REVISION").write_text(ref+"\n")
    sums(folder/"SHA256SUMS",sorted(folder.iterdir()))
    print("Source",ref,len(names),"files")
    for path in sorted(folder.iterdir()):
        print(path.name,path.stat().st_size)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",action="store_true")
    p.add_argument("--out",type=Path,default=Path("release")/TAG)
    a=p.parse_args()
    if a.manifest:
        manifest()
    else:
        package(a.out)
