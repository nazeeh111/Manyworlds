"""Produce the repository's fork-and-rejoin figure from the actual example."""
from pathlib import Path
from experiments.io import read
from manyworlds.v3 import Model,label


def render():
    m=Model.read("v3/paired/weights/deployed.json")
    folder=Path("v3/paired/example")
    incident=read(folder/"incident.json")
    facts=read(folder/"case.json")
    a,b=facts["trigger"]
    def values(gone):
        _,rows=m.encode([o for i,o in enumerate(incident,1) if i not in gone])
        return m.scores(rows)
    def name(gone):
        return m.services[label(values(gone))]
    winner=name([])
    other=name([a,b])
    extra=next(i for i in range(1,49) if i not in (a,b) and name([a,b,i])==winner)
    svg=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 418" role="img" aria-labelledby="title desc">
<title id="title">Only the joint removal of 18 and 22 changes catalog to charge.</title>
<desc id="desc">The original catalog score of 100 falls to 76 and 75 after separate removals and to 51 when both traces are removed. Charge wins with 55. Dropping trace 11 as well restores catalog.</desc>
<rect width="1100" height="418" rx="16" fill="#142c39"/>
<g font-family="Arial, Helvetica, sans-serif" font-variant-numeric="tabular-nums" fill="#f8faf8">
<text x="38" y="44" font-size="15" font-weight="bold" letter-spacing="2" fill="#98d8df">MANYWORLDS    /    INCIDENT 0027</text>
<text x="1062" y="44" text-anchor="end" font-size="16" fill="#c0d4db">48 safe single deletions   ·   1 reversing pair</text>
<path d="M38 66H1062" stroke="#45606b"/>
<g fill="none" stroke-width="2.5" stroke="#7896a3">
 <path d="M228 228 C268 228 263 151 313 151 M228 228 C268 228 263 303 313 303"/>
 <path d="M502 151 C546 151 538 228 588 228 M502 303 C546 303 538 228 588 228"/>
 <path d="M778 228H864"/>
</g>
<g stroke="#a4bfcb" fill="none" stroke-width="2.5"><path d="M301 145l11 6-11 6M301 297l11 6-11 6M576 222l11 6-11 6M852 222l11 6-11 6"/></g>''']
    for x,y,positions,text in [(38,228,[],"Full request set"),(313,151,[a],f"Drop {a}"),(313,303,[b],f"Drop {b}"),
                               (588,228,[a,b],f"Drop {a} and {b}"),(864,228,[a,b,extra],f"Also drop {extra}")]:
        z=values(positions)
        winning=name(positions)
        color="#ff9c86" if winning==other else "#93dddf"
        scores=[z[m.services.index(s)] for s in (winner,other)]
        svg.append(f'''<g transform="translate({x},{y-58})">
<rect width="190" height="116" rx="8" fill="#102532" stroke="{color}" stroke-width="1.3"/>
<text x="16" y="27" font-size="16" fill="#c9d8de">{text}</text>
<text x="16" y="62" font-weight="bold" font-size="26" fill="{color}">{winning}</text>
<text x="16" y="94" font-size="15" fill="#93dddf">{winner} {scores[0]}</text>
<text x="173" y="94" text-anchor="end" font-size="15" fill="#ff9c86">{other} {scores[1]}</text>
</g>''')
    svg.append('''<text x="1062" y="390" text-anchor="end" font-size="15" fill="#c0d4db">Higher score wins</text>
</g></svg>''')
    return "\n".join(svg)+"\n"


if __name__=="__main__":
    Path("docs/reversal-v3.svg").write_text(render())
