"""Render the research report from released measurements. Requires reportlab 4.4.10."""
import argparse
from fractions import Fraction
import gzip
import json
from math import comb
from pathlib import Path
import statistics

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

W,H=612,792
L,R=48,564
D=R-L
ink="#142C39"
muted="#49606A"
blue="#006481"
coral="#BE422B"
pale="#E3EEF0"
wash="#F4F4EF"
sand="#F8E6DA"
rule="#C7D3D3"
paper="#FDFCF9"
white="#FFFFFF"
normal="Helvetica"
bold="Helvetica-Bold"
serif="Times-Roman"
display="Times-Bold"
italic="Times-Italic"
mono="Courier"
base="https://github.com/nazeeh111/Manyworlds"
site="https://nazeeh111.github.io/Manyworlds/v3.html"
root=base+"/blob/v3.0.0/"
destination="output/pdf/Manyworlds-3.pdf"


def read(name):
    return json.loads(Path(name).read_bytes())


def records(name):
    with gzip.open(name,"rt") as f:
        return [json.loads(line) for line in f]


def txt(x,y,value,sz=10,face=normal,color=ink,align="left",width=None):
    text=str(value)
    length=stringWidth(text,face,sz)
    if width and length>width+.1:
        raise ValueError((number,"wide",round(length),width,text))
    left=x-length*({"right":1,"center":.5}.get(align,0))
    if left<0 or left+length>W or y>H-16 or y<12:
        raise ValueError((number,"outside",left,y,text))
    c.setFillColor(HexColor(color))
    c.setFont(face,sz)
    c.drawString(left,H-y,text)
    return length


def lines(y,body,x=L,w=D,sz=12,leading=16,face=serif,color=ink,end=730):
    rows=simpleSplit(body,face,sz,w)
    for text in rows:
        txt(x,y,text,sz,face,color,width=w+.5)
        y+=leading
    if y-leading>end+.1:
        raise ValueError((number,"bottom",y-leading,end,body[:60]))
    return y


def line(x,y,right,bottom,col=rule,stroke=.7,dash=None):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(stroke)
    c.setDash(dash or [])
    c.line(x,H-y,right,H-bottom)
    c.setDash([])


def rect(x,y,w,h,col):
    c.setFillColor(HexColor(col))
    c.rect(x,H-y-h,w,h,stroke=0,fill=1)


def dot(x,y,r,col):
    c.setFillColor(HexColor(col))
    c.circle(x,H-y,r,stroke=0,fill=1)


def link(x,y,name,url,sz=9,color=blue):
    w=txt(x,y,name,sz,bold,color)
    line(x,y+2,x+w,y+2,color,.45)
    c.linkURL(url,(x,H-y-3,x+w,H-y+sz),relative=0,thickness=0)
    return w


def words(x,y,title,desc,w=242):
    txt(x,y,title,12,bold,ink,width=w)
    return lines(y+20,desc,x,w,11.6,15)


def page(title,section,path,sub=None):
    global number
    if number:
        c.showPage()
    number+=1
    rect(0,0,W,H,paper)
    key="p"+str(number)
    c.bookmarkPage(key)
    c.addOutlineEntry(title,key)
    txt(L,36,"MANYWORLDS    /    03",9,bold,blue)
    txt(R,36,section.upper(),9,bold,muted,"right")
    line(L,48,R,48,ink,.9)
    line(L,747,R,747,rule,.6)
    link(L,765,path,root+path,8.5)
    txt(R,765,"%02d   /   12"%number,9,bold,muted,"right")
    if number>1:
        txt(L,91,title,28,display,ink,width=D)
        if sub:
            lines(117,sub,sz=13.4,leading=17,face=serif,color=muted,end=153)


def caption(y,detail,w=D):
    return lines(y,detail,w=w,sz=9.2,leading=12.6,face=normal,color=muted)


def label(y,text,x=L):
    txt(x,y,text.upper(),9.1,bold,blue)


def metrics(y,items):
    span=D/len(items)
    line(L,y,R,y)
    for i,(value,note) in enumerate(items):
        x=L+i*span
        txt(x,y+32,value,24,display,ink,width=span-3)
        txt(x,y+49,note,9.4,normal,muted,width=span-3)
    line(L,y+64,R,y+64)


def table(y,headers,rows,widths,highlight=(),step=25,fs=10.2):
    if sum(widths)!=D:
        raise ValueError(("column widths",sum(widths)))
    for j,r in enumerate([headers,*rows]):
        x=L
        if j==0:
            rect(x,y-16,D,step,ink)
        elif j-1 in highlight:
            rect(x,y-16,D,step,pale)
        else:
            line(x,y+step-16,R,y+step-16,rule,.4)
        for i,(w,text) in enumerate(zip(widths,r,strict=True)):
            align="right" if i else "left"
            heavy=j==0 or (j-1 in highlight)
            col=white if j==0 else blue if heavy else ink
            txt(x+w-7 if i else x+7,y,text,fs-.6 if j==0 else fs,bold if heavy else normal,col,
                align=align,width=w-13)
            x+=w
        y+=step
    return y


def series(x,y,w,h,values,color,max_y=1):
    points=[(x+i*w/(len(values)-1),y+h*(1-v/max_y)) for i,v in enumerate(values)]
    for a,b in zip(points,points[1:]):
        line(*a,*b,color,2.1)
    for i in range(0,len(points),12):
        dot(*points[i],2.6,color)


def curves(y,values,legend):
    x=L+37
    w=D-49
    h=146
    for i in range(5):
        yy=y+h*(1-i/4)
        line(x,yy,x+w,yy,rule,.55)
        txt(x-8,yy+3,f"{i*25}%",8.7,normal,muted,"right")
    for i in range(0,49,6):
        txt(x+w*i/48,y+h+15,i,9,normal,muted,"center")
    for a,col in zip(values,(blue,coral,muted),strict=False):
        series(x,y,w,h,a,col)
    xx=L+4
    for name,col in zip(legend,(blue,coral,muted)):
        line(xx,y-21,xx+14,y-21,col,2.3)
        xx+=21
        xx+=txt(xx,y-18,name,9.5,bold,col)+20
    txt(L+37,y+h+32,"Share of reversals at each size",8.5,normal,muted)
    txt(R,y+h+32,"Traces deleted",8.5,normal,muted,"right")


def cover():
    page("Manyworlds 3","Service diagnosis   /   Research report","docs/results-v3.md")
    txt(L,116,"Manyworlds",54,display)
    txt(353,116,"3",54,display,coral)
    txt(L,151,"Which missing traces change a diagnosis?",22,serif)
    txt(L,180,"Nazeeh Abdul-Hadi     /     Open weights and executable proofs     /     December 2026",10,normal,muted)
    rect(L,210,D,240,ink)
    txt(L+18,237,"INCIDENT 0027     /     MEASURED WORKER SCORES",9,bold,"#B1D9DE")
    x0=L+100
    top=272
    step=40
    names=["All 48","Drop 18","Drop 22","Drop both"]
    for i,(name,a) in enumerate(zip(names,example["scores"],strict=True)):
        y=top+i*step
        vals=a["scores"]
        txt(L+18,y+4,name,10.5,bold,white)
        for j,s in enumerate((1,2)):
            w=vals[s]*2.63
            col=["#8DDBDD","#FF9A79"][j]
            at=y-9+j*12
            rect(x0,at,w,8,col)
            txt(x0+w+6,at+7,vals[s],9,bold,col)
        txt(R-16,y+4,a["label"],12,bold,"#8DDBDD" if a["label"]=="catalog" else "#FF9A79","right")
    txt(L+18,433,"Blue bars show catalog. Orange bars show charge. Higher scores win.",9.4,normal,white)
    label(486,"One reversal among 1,128 pairs")
    lines(510,"Every single deletion leaves catalog ahead. Removing traces 18 and 22 together tips the result to charge, 55 to 51. Remove one more trace, 11 or 15, and catalog wins again. The diagnosis can change twice as evidence disappears.",sz=13.2,leading=17.2,end=560)
    lines(591,"We trained a trace classifier whose decisions can be counted exactly over every subset of a 48-trace incident. Each trace can vote for at most one service. That restriction lets histories rejoin and makes compact archives checkable. It also costs flexibility. On the replication, the trained model got 682 of 768 injected services right, behind a simpler timing rule at 692.",sz=12.2,leading=16.1,end=670)
    line(L,686,R,686)
    link(L,711,"Replay incident 0027",site+"#subsets/paired/0027",10)
    link(L+178,711,"Download the release",base+"/releases/tag/v3.0.0",10)
    link(L+365,711,"Read the model code",root+"manyworlds/v3/model.py",10)


def architecture():
    page("Which histories can rejoin?","01   /   Model","docs/all-subsets.md",
         "A surviving trace always has the same vote. The rest of the algorithm works with integer scores and exact multiplicities.")
    label(174,"The model")
    lines(196,"An observation is one complete request trace with its linked logs. The encoder reads durations and alarms for each worker and the strongest competing evidence within the same trace. A trained finite table assigns each worker a six-bit vote. An exact tie for the strongest local vote cancels it. No other trace enters this step.",end=256)
    lines(274,"An active trace belongs to one worker and one of three channels, covering timing, warnings and failures. Add the strongest five surviving votes in each channel. The largest channel sum gives the worker score. The first service in the sorted roster wins a positive tie. Zero evidence has a separate outcome.",end=338)
    rect(L,355,D,144,wash)
    txt(L+14,376,"A LOCAL MERGE     /     TWO EQUAL VOTES OF 24 POINTS",9,bold,blue)
    for x,y,r,title in [(95,432,19,"0"),(246,403,19,"24"),(246,461,19,"0"),(408,432,19,"24")]:
        dot(x,y,r,blue if x==408 else ink)
        txt(x,y+4,title,12,bold,white,"center")
    for a,b in [((114,432),(226,403)),((114,432),(226,461)),((265,403),(389,432)),((265,461),(389,432))]:
        line(*a,*b,muted,1.1)
    for x,y,text in [(155,409,"Keep A"),(155,465,"Drop A"),(309,406,"Drop B"),(309,467,"Keep B")]:
        txt(x,y,text,9.2,normal,muted,"center")
    txt(440,429,"One slot filled",10,bold,blue)
    txt(440,444,"Two histories",10,normal,ink)
    caption(516,"Both branches lose one trace and leave one 24-point vote. Add the two counts. The other two branches, keeping both and dropping both, are omitted from this illustration.")
    label(571,"Counting every deletion size")
    lines(593,"Process votes in descending order. Each state records the number of filled positions and the sum. It carries a polynomial whose coefficient at degree k counts histories with k deletions. Keeping a trace leaves the degree unchanged. Dropping it raises the degree by one. Once five votes survive, a binomial expansion accounts for the rest.",end=650)
    lines(672,"Channels use disjoint traces. Multiply cumulative counts to obtain the distribution of their maximum. Combine services in score and priority order. Inactive traces add free choices. Packing each coefficient into 49 bits prevents carries at 48 traces.",end=726)


def proofs():
    page("Two directions of verification","02   /   Evidence","formal/TwoSurvivors.lean",
         "We tested every zero-, one- and two-trace deletion. We also tested every case with zero, one or two surviving traces. The latter can establish a much stronger guarantee.")
    words(L,178,"Start with everything","Remove zero, one or two observations. Rebuild worker times, alarms and local votes from every surviving span and log. Compare all service scores, including ties. This checks a near-full deletion certificate.",236)
    words(318,178,"Start with almost nothing","Keep only zero, one or two observations. One survivor identifies its weight. Two positive votes add within a channel. In separate channels only the larger counts. The pair reveals the channel relation.",246)
    line(L,296,R,296)
    label(320,"Why the second test reaches all subsets")
    lines(342,"For a fixed service, let each observation carry a nonnegative weight in at most one channel. At any rank of at least two, matching every single and pair survivor score fixes both the weights and the partition of positive votes into channels. The channel names may differ. Every larger subset must then have identical scores. This applies to each service separately.",end=416)
    link(L,436,"Lean proof of the survivor theorem",root+"formal/TwoSurvivors.lean")
    label(475,"How a shortest witness is proved")
    lines(497,"Choose a positive target service. Leave its votes intact. Every earlier rival must finish strictly below its score and every later rival may tie. Within each rival channel, remove strongest votes first, counting backups until the target wins. No deletion of the same cardinality can lower that channel further.",end=560)
    lines(580,"The bounds add because each trace occurs in at most one channel. Their union attains the target. Removing target evidence cannot help. To remove all support, delete every active vote. The nearest different attainable outcome gives the first reversal.",end=628)
    link(L,652,"Lean proof of the channel bound and sum",root+"formal/Minimum.lean")
    line(L,672,R,672)
    caption(694,"The formal proofs concern mathematical statements. Input authenticity, parsing, program equivalence, model training and the physical cause of a fault remain outside Lean. A separate integer solver checks that a cheaper mask cannot reach each target.")


def repair():
    page("Deletion and repair diverge","03   /   First study","docs/plan-v3.md",
         "Each plan ran three times. The same request was issued with the fault, with the unchanged fault again, and with just the primary fault switched off.")
    t=one["intervention"]
    metrics(167,[(f'{t["repair_change"]} / 768',"changed after switching off"),(str(t["repeat_change"]),"changed on a repeat"),(str(768-t["label_agreement"]),"different final answers")])
    lines(261,"The order of the three calls was randomized at each request position. Inputs, route, background actions and missing-signal masks were matched. Local execution times could still vary. The repeat arm measures how often that alone changes the top diagnosis.",end=310)
    label(346,"Which change did the classifier see?")
    for i,(name,value,col) in enumerate([("Repeat",t["repeat_change"],muted),("Delete affected traces",t["affected_deletion_change"],blue),("Switch fault off",t["repair_change"],coral)]):
        y=378+i*31
        txt(L,y,name,10.5,normal)
        rect(L+127,y-10,320,11,pale)
        rect(L+127,y-10,320*value/768,11,col)
        txt(R,y,f"{100*value/768:.1f}%",10.5,bold,col,"right")
    caption(466,"Each bar is the fraction of 768 original answers that changed. Switching off the primary fault changed 61.59 percentage points more answers than repeating it. The nominal paired 95% interval is 57.55 to 65.62 points.")
    lines(520,"Deleting every trace directly affected by the intervention agreed with the switched-off diagnosis in 584 plans. In 70 of the other 184, the two tests disagreed even about whether the diagnosis changed. Only 200 of 319 reported minimum witnesses touched a primary-affected trace.",end=578)
    lines(601,"The first model got 617 of 768 injected services right. It was stable and correct on 410. Another 39 stable answers were wrong. Version 2 got 637 right on these same incidents. The new design made exact counting easier at a cost in observed accuracy.",end=653)
    line(L,672,R,672)
    caption(694,"The programmed intervention is a real change to the local workers. A production repair can have different effects. The 768 plans entered the next study as development material after these outcomes were public.")
    link(L,730,"Replay a matched intervention",site+"#repair/first")


def second():
    page("Did the extra training help?","04   /   Replication","docs/paired-plan.md",
         "On 768 new injections the selected neural model trailed a simple timing rule by ten correct diagnoses. Its matched training term had no clear benefit here.")
    metrics(167,[(str(two["models"]["clock-matched"]["correct"]),"correct of 768 injected"),("473","correct and stable"),("4","stable failures")])
    names=[("clock-matched","Matched intervention loss"),("clock-repeat","Repeat without repair loss"),
           ("clock-incident","Single execution loss"),("clock-robust","Matched plus margin"),
           ("clock-rule","Simple timing and alarm rule"),("first","First deployment"),("v2","Version 2")]
    table(267,["Model on the same inputs","Correct","Stable right","Stable wrong"],
          [[text,*[two["models"][key][s] for s in ("correct","stable_correct","stable_wrong")]] for key,text in names],
          [235,78,102,101],(0,4),step=23)
    caption(456,"All stable errors are failures. The deployed model wins 12 and loses 22 cases against the timing rule. Its paired difference is -1.30 points with a nominal 95% interval from -2.79 to +0.18. The rule uses calibrated clocks.")
    lines(517,"Training uses 767 older plans and 193 for development. The matched term asks the programmed service to lose evidence when switched off, beyond its repeat variation. The deployed table averages three neural fits. Inference sees one trace at a time and has no access to a repeat, a fault label or a repaired execution.",end=577)
    lines(600,"The extra loss won three and lost five calls against the repeat-only fit. Compared with the timing rule, the matched model did better on rejection (179 against 172) and worse on wait (162 against 172). These breakdowns are descriptive.",end=651)
    line(L,666,R,666)
    caption(685,"The overall 682/768 is 88.80% with a nominal Wilson 95% interval of 86.38% to 90.84%. The four strata have 192 cases each. Correct counts were 188 ordinary, 175 shifted, 157 with overlapping faults and 162 with masked signals. One host and related workloads limit generalization.")


def direct():
    page("Charge for the states actually visited","05   /   Training ablation","docs/economy-plan.md",
         "A trace count alone is a weak measure of verification cost. Two different sets of votes can reach the same partial sum and share all subsequent work.")
    label(170,"A discrete training objective")
    lines(193,"Search integer tables using the same three starts, parameter grid and coordinate orders. Both arms reward correct original decisions and stable correct calls, and penalize unsupported calls and stable errors. Only the priced arm pays for every live channel state and each distinct attainable service score.",end=254)
    lines(279,"We computed these charges using bitsets of reachable sums. A bit represents one attainable sum at a given rank. The union over a service's channels gives its attainable maxima because all other channels can be empty. The ordinary counter independently checked the charges on all 1,536 development-pool incidents.",end=340)
    label(377,"A third freeze and 600 new windows")
    names=[("state","Priced"),("accuracy","Zero state price"),("timing_rule","Timing rule"),("paired","Replication model")]
    rows=[]
    for k,text in names:
        d=three["all"][k]
        rows.append([text,d["correct"],d["stable_correct"],d["stable_wrong"],f'{d["work"]:,}',f'{d["count_us"]["p50"]:.2f}'])
    table(410,["Candidate","Correct","Stable right","Stable wrong","States","Count µs"],rows,[134,58,84,89,78,73],(0,),step=23,fs=9.7)
    caption(535,"The last two columns measure all-size verification. States are totals. The time is the median native count on encoded inputs. A fresh reference compared all near-full and near-empty service scores in every arm.")
    a,b=three["all"]["state"],three["all"]["accuracy"]
    q=b["state_minus_this"]
    lo,hi=q["ci95_pp"]
    delta=a["correct"]-b["correct"]
    lines(590,f'The priced arm visited {100*(1-a["work"]/b["work"]):.2f}% fewer states and diagnosed {-delta} fewer incidents correctly. It won {q["win"]} and lost {q["loss"]} windows against the zero-price arm. The paired difference was {q["delta_pp"]:+.2f} percentage points, with a nominal 95% interval from {lo:+.2f} to {hi:+.2f}.',end=648)
    line(L,670,R,670)
    caption(692,"This separate test adds a fifth stratum where the primary command magnitude is divided by three. Rejection and retry flags remain observable. Training and selection used both earlier cohorts. No table was reselected after this comparison.")


def storage():
    page("A byte budget has two jobs","06   /   Retention","v3/paired/results/policies.csv",
         "A complete record lets an engineer re-examine a request. A two-byte vote beside its ID lets a frozen model replay a deleted observation. These have different value.")
    label(166,"Replication   /   768 incidents   /   JSON body accounting")
    names=[("full","All traces"),("head20","Head probability"),("collector","Static Collector"),("uniform_20","Uniform"),
           ("tail_20","Error first"),("unisage_20","UniSage order"),("raw_cap_20","Capped raw"),("certified","Raw through two"),
           ("votes","Index only"),("pivotal_20","Index + pivotal")]
    rows=[]
    for k,text in names:
        d=two["policies"][k]
        rows.append([text,f'{d["share"]:.2f}%',d["correct"],d["stable_wrong"],f'{d["changes"]:,}',f'{d["recall"]:.1f}%'])
    table(198,["Policy","Share","Correct","Stable wrong","Changes","Raw recall"],rows,[130,64,69,98,80,75],(0,9),step=23,fs=9.8)
    caption(456,"Changes are disagreements with full evidence across 903,936 original, single and double deletion masks. Raw recall counts primary-affected traces kept in full. Head is a 20% probability. The static Collector and certified raw policies have no ceiling. The other sampling rows use a hard 20% cap. Index only stores no raw traces.")
    lines(519,"The index alone cost 727,572 bytes for 78,594,628 input bytes. Adding pivotal records raised the charge to 15,340,061 bytes, retaining 3,221 of 4,158 affected traces. Without the index those records alone got 680 right and disagreed with 7,005 masked diagnoses.",end=574)
    lines(598,"The capped raw method also got 682 right. It changed 840 masked outcomes and made seven stable errors. Removing competing evidence can hide fragility even when top-one accuracy is unchanged.",end=650)
    line(L,665,R,665)
    caption(687,"The adapter uses pinned UniSage trace and log code with no metric stream, then packs whole traces by rank. The anomaly ranking was empty on 183 windows and the adapter used the edge-case order. All methods use the same downstream classifier.")
    link(L,731,"Inspect both 10% and 20% ceilings",site+"#results/paired")


def compression():
    page("A percentage depends on its denominator","07   /   Collector replay","v3/otel/README.md",
         "The primary 20% budget is measured against uncompressed JSON. What if the store already uses compressed protobuf?")
    label(170,"Measure the actual bytes")
    lines(193,"The Collector emitted protobuf payloads for all 46,080 requests. After checking IDs, we removed the file framing, grouped requests by incident and signal, and gzipped each group. On the injected windows the denominator fell from 78,594,628 to 6,511,379 bytes.",end=244)
    lines(263,"The original 20% index-plus-raw choice used 34.56% on this basis after compression. A separate experiment recompressed after each proposed addition and enforced a cap for each window. This ranking is greedy. It guarantees the file size for each successful write.",end=315)
    label(346,"Actual hard caps   /   exploratory comparison")
    rows=[]
    for k,name in [("uniform_20","Uniform"),("tail_20","Error first"),("unisage_20","UniSage"),("pivotal_20","Raw pivotal"),
                   ("index_20","Full IDs"),("s20","Sparse IDs"),("index_10","Full IDs"),("s10","Sparse IDs")]:
        d=sparse["policies"][k[1:]] if k.startswith("s") else capped["policies"][k]
        complete=d["completed"]
        rows.append([name,k[-2:]+"%",complete,d.get("correct",0),d.get("stable_wrong","-"),
                     f'{d["share"]:.2f}%' if d["share"] is not None else "n/a",f'{d["recall"]:.1f}%'])
    table(377,["Policy","Cap","Completed","Right","Stable wrong","Bytes","Raw recall"],rows,
          [105,44,74,52,92,73,76],(5,7),step=21,fs=9.5)
    caption(577,"Full IDs could not fit a 10% cap on any window. Those unresolved writes receive zero credit. Sparse IDs keep all positions and omit only unretained zero-vote IDs. They preserve the scores but cannot establish full membership. Raw recall is for injected traces.")
    lines(646,"A second rule keeps every potential ballot from spans and worker logs. The log join recovered 38 positive votes missed by the span rule. The combined screen kept 4,152 of 4,158 affected traces and cost 34.95% of compressed bytes, with no hard cap.",end=704)
    link(L,730,"View the actual Collector configuration",root+"v3/otel/collector.yaml")


def dependence():
    page("When missing traces travel together","08   /   Outage stress","docs/group-plan.md",
         "Set each trace's chance of loss to 19%. Remove entire routes, consecutive batches of four, or the union of both. The same individual risk can yield different answers.")
    label(167,"Probability of a change by loss pattern")
    g=two["groups"]
    for j,(k,name) in enumerate([("independent","Independent"),("route","Routes"),("batch","Batches of four"),("both","Routes and batches")]):
        y=203+j*34
        rate=g["laws"][k]["flip"]
        txt(L,y,name,10.4,normal)
        rect(L+132,y-10,312,12,pale)
        rect(L+132,y-10,312*rate/12,12,blue if not j else coral)
        txt(R,y,f"{rate:.2f}%",11,bold,ink,"right")
    caption(332,"The first three laws use 19% per independent cause. In the fourth, each of six routes and twelve batches fails independently with probability 10%. Each trace belongs to one of each. Its chance of survival is 0.9 × 0.9.")
    metrics(375,[("80 / 477","stable calls broken by one group"),("163.5","median decision nodes"),("251,658,240","assignments checked")])
    lines(472,"A reduced decision diagram tests routes before batches. Each node represents a question about one group. Equal continuations share a node. The calculation can stop early when the votes guaranteed to survive already defeat even the strongest possible rivals.",end=530)
    lines(550,"We checked every one of the 262,144 assignments per window with a separate C++ evaluator that rebuilt the union of missing traces and rescored the incident. The representation can still grow exponentially. In the 768 injected windows, the largest graph contained 1,024 decision nodes.",end=615)
    lines(639,"Combined losses increased reversal risk on 581 incidents and lowered it on 184. Three were unchanged. Signed changes ranged from -24.47 to +16.64 percentage points. Grouping can preserve the original leader by removing rival evidence at the same time.",end=700)
    link(L,730,"Inspect incident 0389, chosen for its large absolute difference",site+"#outages/paired/0389")


def prices():
    page("The loss histogram is still insufficient","09   /   Sharp bounds","docs/dependence.md",
         "Fix every trace's loss probability and the entire distribution of how many disappear. The remaining freedom is which traces disappear together.")
    r=risk["incidents"]
    metrics(168,[(f'{r["lower"]:.2f}%',"mean minimum risk"),(f'{r["independent"]:.2f}%',"independent loss"),(f'{r["upper"]:.2f}%',"mean maximum risk")])
    label(267,"Incident 0027   /   condition each law on how many were lost")
    curves(317,[bounds["lower"]["curve"],bounds["upper"]["curve"],[1-mass/comb(48,k) for k,mass in enumerate(counts[1])]],
           ["Lowest-risk law","Highest-risk law","Independent law"])
    caption(515,"These curves condition distributions optimized across all sizes together. Individual conditional rates can cross. Each law matches 19% loss for every trace and all 49 binomial size probabilities. The upper law reverses the answer about 38% of the time. Independent loss reverses it about 5.37% of the time.")
    lines(579,"An exact integer solver constructs two mixtures over deletion masks. For the upper endpoint, signed prices per trace plus a constant for each deletion size must cover the reversal indicator everywhere. The expected price is fixed by the constraints. The mixture attains it. Negate the indicator to get the other endpoint.",end=631)
    lines(655,"A separate checker verifies the mixtures and every price inequality. All 960 windows passed. These are per-window extrema. One fixed incident-independent outage process need not attain their average. The study is exploratory.",end=711)
    link(L,731,"Lean proof of the expectation argument",root+"formal/Dependence.lean")


def cost():
    page("Measure the same question","10   /   Computation","v3/paired/results/summary.json",
         "The cost of a minimum-depth check, the cost of counting every subset and the cost of reading the raw data are different quantities.")
    label(168,"First change through two deletions   /   full stream")
    labels=[("batch","Dense batched"),("support_batch","Batched on support"),("bounded_batch","Batched with bound"),
            ("bounded_branch","Branch with bound"),("direct_dense","Direct on dense input"),("direct_packed","Direct on packed input")]
    rows=[]
    for key,name in labels:
        rows.append([name,*[f'{s["policies"]["full"]["time_us"][key]["p50"]:.3f}' for s in (one,two)]])
    table(200,["Native method","First study µs","Replication µs"],rows,[232,142,142],(4,),step=23)
    caption(375,"Median thread CPU time on an Apple arm64 host. Each method returns the same change depth or no-change sentinel. The first five use the same dense input. The packed method starts from another representation. These kernel times exclude OTLP parsing and encoding.")
    label(438,"All-size and per-trace questions")
    lines(460,"The native counter returns 343 integers per input. The median over all 960 replication windows was 7.45 microseconds, compared with 334.77 for the packed Python method. Both operate on encoded observations. The independent prefix checker starts with the original telemetry.",end=515)
    lines(537,"A trace can matter only when adding it changes the winner to its owner. Count those transitions across random arrival orders. A reverse pass multiplies the number of histories entering a state by the difference between its keep and drop continuations. Every influence count agreed with re-evaluation, across 2,211,840 coefficients.",end=600)
    lines(620,"The reverse calculation took a median 1.11 milliseconds against 4.01 for re-evaluation. The primary policy benchmark retained its original implementation. On the full replication incidents, portable decode plus audit took 6.67 milliseconds. Reading a votes-only archive plus audit took 0.44 milliseconds.",end=676)
    line(L,690,R,690)
    caption(709,"The reported timing excludes collection and transport. File selection takes additional work. CPU timing on this shared host cannot establish throughput, wall latency or a fleet-wide cost reduction.")


def limitations():
    page("What the certificates leave open","11   /   Limits and sources","docs/research-v3.md",
         "A stability proof says what the model would do if evidence went missing. The injected service is known here only because the benchmark controls the workers.")
    label(163,"Scope of the evidence")
    items=[
        ("01","A diagnostic error can be stable.",
         "The four replication errors stable through two deletions are incidents 0063, 0459, 0587 and 0660. Three had masked signals and one had an overlapping fault. All four earned zero diagnostic credit."),
        ("02","No injected fault is a separate test.",
         "The gate using deletion counts got 531 of its 546 calls right and made eight calls on 192 controls. It withheld 222 injected cases. The local-feature gate got 532 of 548 right with nine control calls. No threshold here guarantees future precision."),
        ("03","The first independent checker had a ceiling.",
         "It completed 2,215 of 2,304 executions. The 89 unresolved checks remain recorded. A separate prefix enumeration agreed on all 2,304. The replication froze this second method before collection."),
        ("04","Transfer remains limited.",
         "On 49 previously public Nezha episodes, the first conversion and a fixed mapping got 32 right. Four stable errors and one unsupported case failed. The wider integer implementation matched 187,989 counts up to 555 traces. This was retrospective."),
    ]
    for i,(n,title,detail) in enumerate(items):
        y=192+i*88
        txt(L,y,n,16,display,coral)
        txt(L+40,y,title,11.2,bold)
        lines(y+18,detail,L+40,D-40,11.5,14.5,end=y+67)
    line(L,536,R,536)
    label(560,"Selected antecedents and verification paths")
    refs=[
        ("Cache reuse","PagedAttention","https://arxiv.org/abs/2309.06180","SAFE-KV","https://arxiv.org/abs/2610.15186"),
        ("Explanations","Classifier compilation","https://www.ijcai.org/Proceedings/2018/708","Tractable explanations","https://arxiv.org/abs/2007.14045"),
        ("Dependence","Extremal probabilities","https://doi.org/10.1137/21M1442504","Probabilistic satisfiability","https://ijcai.org/proceedings/2011/96"),
        ("Telemetry","Hindsight","https://www.usenix.org/conference/nsdi23/presentation/zhang-lei","UniSage","https://arxiv.org/abs/2509.26336"),
        ("Reproduction","Independent checker",root+"check_counts.py","Experiment instructions",root+"docs/reproduce-v3.md"),
    ]
    for i,(context,a,url,b,v) in enumerate(refs):
        y=586+i*21
        txt(L,y,context,9.5,normal,muted)
        link(L+127,y,a,url)
        link(L+316,y,b,v)
    caption(705,"Links open primary sources and versioned code. The review documents the design choices, related research and unresolved questions. No priority claim or independent third-party custody is implied.")


def load_bounds():
    cert=read("v3/paired/example/dependence.json")
    out={}
    for k in ("lower","upper"):
        x=cert[k]
        totals=[0]*49
        flipped=[0]*49
        for drop,mass in x["atoms"]:
            pools=[[[] for h in range(3)] for i in range(6)]
            for r,n,d in zip(cert["types"],cert["sizes"],drop,strict=True):
                if r:
                    s,h,w=r
                    pools[s][h].extend([w]*(n-d))
            scores=[max(sum(sorted(seq)[-5:]) for seq in pool) for pool in pools]
            same=max(scores)>0 and scores.index(max(scores))==1
            totals[sum(drop)]+=mass
            flipped[sum(drop)]+=mass*int(not same)
        if Fraction(sum(flipped),sum(totals))!=Fraction(x["rate"]):
            raise ValueError("endpoint mismatch")
        out[k]={"curve":[a/b for a,b in zip(flipped,totals)]}
    return out


def render(out):
    global c,number,one,two,three,risk,capped,sparse,example,bounds,counts
    one=read("v3/results/summary.json")
    two=read("v3/paired/results/summary.json")
    three=read("v3/economy/results/summary.json")
    risk=read("v3/paired/results/dependence.json")
    capped=read("v3/paired/results/compressed.json")
    sparse=read("v3/paired/results/sparse.json")
    example=read("v3/paired/example/case.json")
    bounds=load_bounds()
    counts=read("v3/paired/example/counts.json")["counts"]
    number=0
    out.parent.mkdir(parents=True,exist_ok=True)
    c=canvas.Canvas(str(out),pagesize=(W,H),pageCompression=1,invariant=True)
    c.setAuthor("Nazeeh Abdul-Hadi")
    c.setCreator("Manyworlds research report")
    c.setTitle("Manyworlds 3 | Which missing traces change a diagnosis?")
    c.setSubject("Open-weight service diagnosis, exact subset counts, loss dependence and telemetry retention")
    for section in [cover,architecture,proofs,repair,second,direct,storage,compression,dependence,prices,cost,limitations]:
        section()
    if number!=12:
        raise ValueError("page count")
    c.save()
    print("Rendered",number,"pages to",out,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path(destination))
    render(p.parse_args().out)
