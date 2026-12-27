"""Materialize one incident from the released dataset, without its label."""
import argparse
from pathlib import Path

from .io import stream
from manyworlds.otlp import write_requests
from manyworlds.model import canonical


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",help="for example test-0017")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--otlp",action="store_true",help="write a new directory of OTLP JSON requests")
    args=parser.parse_args()
    split=args.case.split("-")[0]
    if split not in ("train","dev","test"):
        parser.error("unknown split")
    for key,obs in stream("data",split):
        if key!=args.case:
            continue
        if args.otlp:
            if not args.out:
                parser.error("supply a new --out directory")
            write_requests(obs,args.out)
        elif args.out:
            with args.out.open("xb") as f:
                f.write(canonical(obs)+b"\n")
        else:
            print(canonical(obs).decode())
        return
    parser.error("unknown incident")


if __name__=="__main__":
    main()
