"""Create the GitHub source figure directly from the four fresh score rows."""
import csv
from pathlib import Path


def svg():
    with Path("examples/worlds.csv").open() as f:
        rows={(r["trace_a"],r["trace_b"]):r for r in csv.DictReader(f)}
    states=[(("",""),"Full input"),(("9",""),"Without 9"),(("10",""),"Without 10"),(("9","10"),"Without both")]
    rival=int(rows["",""]["stock"])
    assert all(int(rows[mask]["stock"])==rival for mask,_ in states)
    assert sum(r["diagnosis"]!="charge" for r in rows.values())==1
    assert len(rows)==1177
    def y(z):
        return 456-z*.222
    ink,muted,accent="#f5f5f7","#b5b6bd","#ff8192"
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 600" role="img" aria-labelledby="incident-title incident-desc">',
         '<title id="incident-title">Only traces 9 and 10 together reverse the diagnosis</title>',
         '<desc id="incident-desc">Charge scores 1,296 with all observations, 850 without trace 9, 864 without trace 10, and 418 without both. Stock holds at 434 and wins the final comparison by 16 points.</desc>',
         '<rect width="960" height="600" rx="10" fill="#151519"/>',
         '<g font-family="Public Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="20" fill="'+ink+'" style="font-variant-numeric:tabular-nums">',
         '<text x="46" y="58" font-size="34" font-weight="600">When two traces disappear</text>',
         '<text x="46" y="96" fill="'+muted+'">Charge wins every single deletion. One of 1,128 pairs gives stock the lead.</text>',
         '<text x="916" y="54" text-anchor="end" font-size="17" fill="'+muted+'">Manyworlds  /  test-0017</text>']
    for z in (0,350,700,1050,1400):
        out += [f'<path d="M96 {y(z):.2f}H900" stroke="#ffffff" stroke-opacity="{.28 if z==0 else .09}"/>',
                f'<text x="80" y="{y(z)+6:.2f}" fill="{muted}" font-size="16" text-anchor="end">{z:,}</text>']
    centers=[198,398,598,798]
    for i,((mask,label),center) in enumerate(zip(states,centers)):
        score=int(rows[mask]["charge"])
        gap=score-rival
        color=accent if gap<0 else ink
        top=y(score)
        out += [f'<rect x="{center-61}" y="{top:.2f}" width="122" height="{456-top:.2f}" fill="{color}" fill-opacity="{.20 if gap<0 else .105}" stroke="{color}" stroke-opacity="{.9 if gap<0 else .55}"/>',
                f'<path d="M{center-61} {top:.2f}h122" stroke="{color}" stroke-width="3"/>',
                f'<text x="{center}" y="{top+39:.2f}" fill="{color}" text-anchor="middle" font-size="25" font-weight="600">{score:,}</text>',
                f'<text x="{center}" y="494" text-anchor="middle" font-size="21">{label}</text>',
                f'<text x="{center}" y="532" text-anchor="middle" font-size="24" fill="{color}">{"+" if gap>0 else "−"}{abs(gap):,}</text>']
    ref=y(rival)
    out += [f'<path d="M96 {ref:.2f}H900" stroke="#95c4fb" stroke-width="2" stroke-dasharray="5 5"/>',
            f'<text x="796" y="{ref-15:.2f}" text-anchor="middle" fill="#acd2ff" font-size="19">Stock 434</text>',
            '<text x="46" y="576" font-size="17" fill="'+muted+'">Bars show the charge score. Signed values give its lead over stock.</text>',
            '</g></svg>']
    return "\n".join(out)+"\n"


if __name__=="__main__":
    Path("docs/incident.svg").write_text(svg())
