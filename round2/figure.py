"""Build the repository figure from the same independently verified CSV."""
import argparse
import csv
from pathlib import Path

from experiments.io import read


def figure():
    example=read("v2/examples/case.json")
    with Path("v2/examples/worlds.csv").open() as f:
        rows=list(csv.DictReader(f))
    first,second=example["pair"]
    if len(rows)!=1177 or sum(x["diagnosis"]=="stock" for x in rows)!=1:
        raise ValueError("figure requires the published unique reversal")
    masks=example["scores"]
    if not all(v["scores"][-1]==628 for v in masks):
        raise ValueError("rival moved")
    signal="#ff8394"
    blue="#99c9ff"
    ink="#f2f3f6"
    dim="#bfc4ce"
    paths=[[] for _ in range(6)]
    reversals=[]
    for item in rows[1:]:
        i=int(item["remove_a"])
        j=int(item["remove_b"] or i)
        x,y=52+(i-1)*7,117+(j-1)*7
        margin=int(item["dispatch"])-max(int(item[name]) for name in example["services"] if name!="dispatch")
        if item["diagnosis"]!="dispatch":
            reversals.append((x+3,y+3))
        else:
            paths[min(5,max(0,margin//140))].append(f"M{x} {y}h5v5h-5z")
    x,y=reversals[0]
    out=['<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 1040 496" aria-labelledby="title desc">',
         '<title id="title">One pair changes the diagnosis</title>',
         '<desc id="desc">The trace-pair map contains one reversal at traces 9 and 25. Dispatch scores 1,355 at first, 966 without trace 9, 980 without trace 25 and 591 without both. Stock holds at 628.</desc>',
         '<rect width="1040" height="496" rx="16" fill="#15161b"/>',
         f'<g fill="{ink}" font-family="Public Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" style="font-variant-numeric:tabular-nums">',
         '<text x="36" y="52" font-size="31" font-weight="600">One pair changes the diagnosis</text>',
         f'<text x="1004" y="50" text-anchor="end" font-size="19" fill="{dim}">Manyworlds 2  /  Incident 0200</text>',
         '<path d="M36 78H1004 M413 102V458" stroke="#383b42"/>']
    for seq,color in zip(paths,("#bbc1cb","#a1a6b2","#858a99","#6a707f","#595e6b","#424752")):
        if seq:
            out.append(f'<path fill="{color}" d="{" ".join(seq)}"/>')
    out.extend([
        f'<path d="M{x} 117V{y-10} M51 {y}H{x-10}" stroke="{blue}" stroke-width="2"/>',
        f'<rect x="{x-9}" y="{y-9}" width="18" height="18" fill="#15161b" stroke="white" stroke-width="2"/>',
        f'<path d="M{x} {y-7}l7 7-7 7-7-7z" fill="{signal}"/>',
        f'<text x="{x}" y="108" font-size="18" font-weight="600" text-anchor="middle" fill="{blue}">{first:02d}</text>',
        f'<text x="43" y="{y+6}" font-size="18" font-weight="600" text-anchor="end" fill="{blue}">{second}</text>',
        '<text x="373" y="148" text-anchor="end" font-size="29" font-weight="600">1 / 1,128</text>',
        f'<text x="373" y="176" text-anchor="end" font-size="17" fill="{dim}">pairs reverse it</text>',
        f'<text x="373" y="210" text-anchor="end" font-size="17" fill="{dim}">48 / 48 singles hold</text>',
        '<text x="448" y="123" font-size="22" font-weight="550">Dispatch score</text>'])
    start=610
    scale=.225
    ref=start+628*scale
    out.append(f'<text x="{ref}" y="123" font-size="18" text-anchor="middle" fill="{blue}">Stock 628</text>')
    for j,(label,state) in enumerate(zip(["All 48","Without 9","Without 25","Without both"],masks)):
        value=state["scores"][3]
        color=signal if value<628 else ink
        y=172+j*60
        out.extend([
            f'<text x="448" y="{y+6}" fill="{color}" font-size="19">{label}</text>',
            f'<rect x="{start}" y="{y-6}" width="{1355*scale}" height="12" fill="#2e3038"/>',
            f'<rect x="{start}" y="{y-6}" width="{value*scale}" height="12" fill="{color}"/>',
            f'<text x="1004" y="{y+7}" fill="{color}" font-size="22" text-anchor="end">{value:,}</text>'])
    out.extend([
        f'<path d="M{ref} 137V374" stroke="{blue}" stroke-width="2" stroke-dasharray="4 4"/>',
        '<path d="M448 392H1004" stroke="#383b42"/>',
        '<text x="448" y="431" font-size="22" font-weight="550">Stock wins by 37 points.</text>',
        f'<text x="448" y="460" font-size="17" fill="{dim}">Only the joint removal of traces 9 and 25 crosses the line.</text>',
        '</g></svg>'])
    return "\n".join(out)+"\n"


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=Path("docs/pair-v2.svg"))
    a=ap.parse_args()
    a.out.write_text(figure())
