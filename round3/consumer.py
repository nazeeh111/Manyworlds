"""Exercise downloaded files without importing the development checkout in subprocesses."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from experiments.io import read,sha
from manyworlds.model import require
from .package import ARCHIVE,APP,KIT,PAYLOADS


def verify_files(folder):
    expected={}
    for row in (folder/"SHA256SUMS").read_text().splitlines():
        h,name=row.split("  ",1)
        p=folder/name
        require(p.resolve().is_relative_to(folder) and not p.is_symlink() and sha(p)==h and name not in expected,
                "download differs "+name)
        expected[name]=h
    return set(expected)


def parse_output(cmd,cwd):
    env={k:v for k,v in os.environ.items() if not k.startswith("PYTHON")}
    out=subprocess.run([sys.executable,"-BS",*map(str,cmd)],cwd=cwd,env=env,capture_output=True,text=True)
    require(not out.returncode,"consumer check failed: "+out.stderr[:1000])
    return json.loads(out.stdout) if out.stdout else None


def extract(p,root):
    with zipfile.ZipFile(p) as z:
        require(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"corrupt zip")
        require(all(k.startswith(p.stem+"/") and ".." not in Path(k).parts for k in z.namelist()),"unsafe entry")
        z.extractall(root)
    return root/p.stem


def check(folder,output,revision):
    require((folder/"REVISION").read_text().strip()==revision,"release revision")
    files=verify_files(folder)
    require(files==set(PAYLOADS.values())|{APP,KIT+".zip",ARCHIVE+".zip","REVISION"},"download set")
    output.mkdir(parents=True,exist_ok=False)
    kit=extract(folder/(KIT+".zip"),output)
    source=extract(folder/(ARCHIVE+".zip"),output)
    verify_files(kit)
    require((kit/"REVISION").read_text().strip()==revision,"kit revision")
    for p,name in PAYLOADS.items():
        require(sha(source/p)==sha(folder/name),"external payload "+name)
    app=folder/APP
    demo=parse_output([app,"demo"],output)
    require(demo["all_counts_match"] and demo["reversing_singles"]==[] and demo["reversing_pairs"]==[[18,22]]
            and demo["restored_by_one_more"]==[11,15],"zipapp demonstration")
    require(parse_output(["-m","manyworlds.v3","demo"],kit)==demo,"audit kit demo")
    x=kit/"v3/paired/example"
    model=kit/"v3/paired/weights/deployed.json"
    raw=x/"incident.json"
    frame=output/"new.mw"
    meta=parse_output([app,"otlp",x/"otlp/traces.jsonl","--logs",x/"otlp/logs.jsonl",
                       "--out",frame,"--bytes",19686],output)
    require(sha(frame)==sha(x/"retained.mw")==meta["digest"],"OTLP regeneration")
    res=parse_output([app,"predict",frame,"--archive","--expected",sha(frame),"--drop",18,22],output)
    require(res["diagnosis"]=="charge","archive inference")
    reply=parse_output([app,"export",frame,"--archive","--out",output/"raw-bodies"],output)
    require(reply["positions"]==meta["positions"],"retained raw export")
    cert=output/"proof.json"
    parse_output([app,"audit",raw,"--budget",2,"--out",cert],output)
    require(read(cert)==read(x/"proof.json"),"proof output")
    receipt=parse_output([kit/"check_counts.py",model,raw,cert,"--budget",2,"--counts",x/"counts.json",
                          "--archive",frame,"--cap",19686],output)
    require(receipt["valid"] and receipt["archive"]["valid"],"independent consumer check")
    q=parse_output([app,"outages",frame,"--archive","--groups",x/"groups.json","--loss","1/10"],output)
    require(all(q[k]==v for k,v in read(x/"outages.json").items()),"group replay")
    bounds=output/"loss-bounds.json"
    parse_output([app,"bounds",x/"index.mw","--archive","--out",bounds],output)
    require(read(bounds)==read(x/"dependence.json"),"sharp extrema")
    result=parse_output([kit/"check_dependence.py",model,raw,bounds,"--loss","19/100"],output)
    require(result["valid"],"extrema validation")
    report=parse_output([app,"triage",raw],output)
    require(report["diagnosis"]=="catalog","embedded gate")
    print("Verified all",len(files),"files, demonstration, OTLP, checks, bounds and group witnesses.",flush=True)
    subprocess.run([sys.executable,"-BS","verify_v3.py"],cwd=source,check=True)
    print("Public-bundle smoke test passed",revision,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("revision")
    a=p.parse_args()
    check(a.folder.resolve(),a.out.resolve(),a.revision)
