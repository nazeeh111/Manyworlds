"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const all=q=>[...document.querySelectorAll(q)];
  const dataset=JSON.parse($("evidence").textContent);
  const {N,C,choose,win,eq}=Worlds;
  const labels=[...dataset.services,"No evidence"];
  const strata={shift:"Shifted traffic",loss:"Masked signals",ordinary:"Ordinary",overlap:"Two faults",control:"Control"};
  const views=["subsets","repair","outages","results"];
  const num=n=>n.toLocaleString("en-US");
  const pct=(v,d=2)=>(100*v).toFixed(d)+"%";
  const share=v=>v===0?"0%":v===1?"100%":v<1e-4?"<0.01%":v>0.9999?">99.99%":pct(v);
  const pretty=a=>a.map(i=>i+1).join(", ");
  const service=v=>labels[win(v)];
  const total=q=>q.rows.reduce((s,r)=>s+r[1],0);
  const rawId=key=>key.replace(/^test-/,"");
  const sort=a=>[...a].sort((a,b)=>a-b);
  const quantity=(n,name)=>n+" "+name+(n===1?"":"s");
  const nameCause=i=>i<C?dataset.routes[i]:"Batch "+(i-C+1);
  const causeId=k=>k.startsWith("route/")?dataset.routes.indexOf(k.slice(6)):6+Number(k.slice(6));
  const checked=(el,x)=>el.setAttribute("aria-pressed",String(x));
  const error=msg=>{$("failure").hidden=false;$("failure").textContent=msg};
  const row=(a,b)=>`<div class="row"><span>${a}</span><strong>${b}</strong></div>`;
  const cell=(name,value,match=false)=>`<td data-name="${name}"${match?' class="highlight"':""}>${value}</td>`;
  function button(text,act,parent){
    const b=document.createElement("button");
    b.textContent=text;
    b.onclick=act;
    parent.append(b);
    return b;
  }
  function minPath(paths,origin){
    return paths.filter((v,i)=>i!==origin&&v!==null).sort((a,b)=>a.length-b.length)[0]||[];
  }

  let view,study,profile,report,q,e,hist,witness,lost=[],causes=[],k=2,ceiling=20,steps=[],axis;
  const last={first:dataset.first.report.example,paired:dataset.paired.report.example};
  const different=x=>win(x.arm.repair)!==win(x.arm.deleted);
  const opposite=x=>(win(x.arm.repair)===win(x.scores))!==(win(x.arm.deleted)===win(x.scores));
  const repairExample=dataset.first.cases.find(x=>opposite(x)&&win(x.arm.repeat)===win(x.scores))||
                      dataset.first.cases.find(different);
  const extreme=rawId(dataset.paired.report.outages.largest_gap);
  function navigate(v,s,id,mask){
    s=v==="repair"?"first":v==="outages"?"paired":s;
    id=id??(v==="repair"?repairExample.id:v==="outages"?extreme:last[s]);
    const target="#"+[v,s,...v==="results"?[]:[id]].join("/")+(mask?"/"+(mask.length?mask.map(i=>i+1).join(","):"none"):"");
    if(location.hash===target)load();
    else location.hash=target;
  }
  function load(){
    try{
      $("failure").hidden=true;
      const [requested,source,id,mask]=location.hash.slice(1).split("/");
      view=views.includes(requested)?requested:"subsets";
      study=view==="repair"?"first":view==="outages"?"paired":source==="first"?"first":"paired";
      profile=dataset[study];
      report=profile.report;
      const fallback=view==="repair"?repairExample.id:view==="outages"?extreme:report.example;
      q=profile.cases.find(x=>x.id===id)||profile.cases[Number(fallback)];
      if(view!=="results")last[study]=q.id;
      for(const item of views)$(item).hidden=view!==item;
      for(const b of all("nav button"))checked(b,b.dataset.view===view);
      $("study").value=study;
      $("study").disabled=view==="repair"||view==="outages";
      $("selector").hidden=view==="results";
      $("jumps").replaceChildren();
      if(view==="results")return results();
      const picker=$("window");
      if(picker.dataset.study!==study){
        picker.replaceChildren(...profile.cases.map(x=>new Option(x.id+" · "+strata[x.group],x.id)));
        picker.dataset.study=study;
      }
      picker.value=q.id;
      $("prev").disabled=Number(q.id)===0;
      $("next").disabled=Number(q.id)===profile.cases.length-1;
      e=Worlds.engine(profile,q);
      hist=Worlds.census(e.pools);
      Worlds.verifyTargets(e,q,hist);
      witness=minPath(q.targets,e.who);
      $("truth").innerHTML=q.truth?
        `Injected into <b>${q.truth}</b> · ${q.kind}<br>${q.truth===labels[e.who]?"Correct original diagnosis":"<strong>Incorrect original diagnosis</strong>"}`:
        "Control · No injected fault<br>Calls count as false alarms";
      if(view==="repair")return repairs();
      if(view==="outages")return outages();
      let initial=witness;
      if(mask!==undefined){
        initial=mask==="none"?[]:sort(new Set(mask.split(",").map(z=>Number(z)-1)));
        if(!initial.every(i=>Number.isInteger(i)&&i>=0&&i<N))throw Error("Trace numbers must be between 1 and 48.");
      }
      subsets(initial);
    }catch(ex){error("Stopped. "+ex.message)}
  }
  function jump(text,key){
    if(key==null)return;
    const id=rawId(key);
    const b=button(text,()=>navigate(view,study,id),$("jumps"));
    checked(b,q.id===id);
  }
  function direction(d){
    const adjacent=profile.cases[Number(q.id)+d];
    if(adjacent)navigate(view,study,adjacent.id);
  }
  for(const b of all("nav button"))b.onclick=()=>navigate(b.dataset.view,study);
  $("study").onchange=ev=>navigate(view,ev.target.value);
  $("window").onchange=ev=>navigate(view,study,ev.target.value);
  $("prev").onclick=()=>direction(-1);
  $("next").onclick=()=>direction(1);

  function subsets(initial){
    const pairCase=q.one===0&&q.two===1;
    const stable=q.depth>2;
    const title=e.who===C?"No evidence to support a diagnosis":
      pairCase?"One pair changes the diagnosis":
      stable&&q.truth&&q.truth!==labels[e.who]?"Stable through two losses, still wrong":
      "What changes the diagnosis?";
    $("title").textContent=title;
    $("subhead").textContent=`${q.one} of 48 single deletions and ${num(q.two)} of 1,128 pairs change the original answer.`;
    jump("Unique pair",report.example);
    jump("Stable error",report.failure);
    jump("Control",report.control);
    $("universe").textContent=num(2**48)+" possibilities";
    $("receiptTitle").textContent=`Keep the scores in ${q.indexBytes} bytes · original input ${num(total(q))} bytes`;
    $("receiptText").textContent="The index keeps IDs and votes for this model. It preserves scores for every trace subset. It contains no raw spans or logs.";
    $("receiptFeedback").textContent="";
    $("verify").disabled=false;
    $("download").disabled=false;
    const grid=$("traceGrid");
    grid.replaceChildren();
    e.rows.forEach((r,i)=>{
      const b=button(i+1,()=>select(lost.includes(i)?lost.filter(j=>j!==i):[...lost,i],i),grid);
      b.classList.toggle("active",!!r);
      b.title=info(i);
      b.setAttribute("aria-label","Trace "+(i+1));
      b.onfocus=b.onmouseenter=()=>{$("inspect").textContent=info(i)};
      b.onblur=b.onmouseleave=legend;
    });
    steps=[];
    $("steps").replaceChildren();
    const add=(mask,text)=>{
      const values=e.scores(mask);
      const b=button(text,()=>select(mask),$("steps"));
      const x=document.createElement("b");
      x.textContent=service(values);
      if(win(values)!==e.who)x.className="changed";
      b.append(x);
      b.title=mask.length?"Remove "+pretty(mask):"Restore all observations";
      steps.push({b,mask});
    };
    add([],"Keep all");
    if(witness.length===2){
      for(const i of witness)add([i],"Drop "+(i+1));
      add(witness,"Drop both");
    }else if(witness.length){
      add(witness,witness.length===1?"Drop "+(witness[0]+1):"Drop "+witness.length+" traces");
    }
    if(witness.length>0){
      const extra=e.rows.findIndex((r,i)=>!witness.includes(i)&&win(e.scores([...witness,i]))===e.who);
      if(extra>=0)add(sort([...witness,extra]),"Also drop "+(extra+1));
    }
    legend();
    select(initial);
  }
  function info(i){
    const r=e.rows[i];
    return `Trace ${i+1} · ${dataset.routes[q.rows[i][2]]} · ${num(q.rows[i][1])} bytes · `+
      (r?`${labels[r[0]]} +${r[2]} (${["latency","warning","failure"][r[1]]})`:"no vote")+
      (q.affected.includes(i)?" · injection executed":"");
  }
  function legend(){
    $("inspect").textContent="Bright cells cast a vote. Red cells are removed. Focus a trace to inspect its vote and route.";
  }
  function select(mask,lastTrace){
    lost=sort(mask);
    const after=e.scores(lost);
    const who=win(after);
    const changed=who!==e.who;
    const tie=after.filter(x=>x===after[who]).length>1;
    $("live").innerHTML=`<strong class="${changed?"changed":"original"}">${changed?labels[e.who]+" → ":""}${labels[who]}</strong><span>${who===C?"No positive score":after[who]+" points"}</span>`;
    let note="";
    if(who===C)note=e.who===C?"The starting point is unresolved.":"Every positive ballot is gone.";
    else if(tie)note=`${after.map((a,i)=>a===after[who]?labels[i]:"").filter(Boolean).join(" and ")} tie at ${after[who]}. The earlier service in the roster wins.`;
    else{
      const lead=after[who]-Math.max(...after.filter((x,i)=>i!==who));
      note=`${labels[who]} leads by ${lead} point${lead===1?"":"s"}. `+
        (changed&&lost.length===witness.length?"This is a smallest reversal.":
          `The smallest change takes ${quantity(witness.length,"trace")}.`);
    }
    $("why").textContent=note;
    $("nDrop").textContent=lost.length+" of 48 removed";
    for(const [i,b] of [...$("traceGrid").children].entries())checked(b,lost.includes(i));
    for(const {b,mask:m} of steps)checked(b,eq(lost,m));
    if(lastTrace!==undefined)$("inspect").textContent=info(lastTrace);
    setSize(lost.length);
  }
  function targets(){
    const scores=e.scores(lost);
    $("atK").textContent=`Outcomes at ${k} lost`;
    $("targets").innerHTML=labels.map((name,i)=>{
      const w=q.targets[i];
      const path=w===null?"Unreachable":`<button data-target="${i}">${w.length?(w.length<4?"Drop "+pretty(w):"Drop "+w.length+" traces"):"Keep all"}</button>`;
      return "<tr>"+cell("Service",name)+cell("Full",i===C?"–":e.base[i],i===e.who)+
        cell("Selected",i===C?"–":scores[i],i===win(scores))+
        cell("At "+k+" lost",num(hist[i][k]))+cell("Minimum removal",path)+"</tr>";
    }).join("");
    all("[data-target]").forEach(b=>{
      const i=Number(b.dataset.target);
      b.title="Reach "+labels[i]+" by "+(q.targets[i].length?"removing "+pretty(q.targets[i]):"keeping all traces");
      b.setAttribute("aria-label",b.title);
      b.onclick=()=>{select(q.targets[i]);$("reset").focus({preventScroll:true});$("subsets").scrollIntoView()};
    });
    $("targetNote").textContent="Counts group all deletions of the chosen size. Scores use only the traces you selected above. A target with no supporting vote cannot be reached by removing evidence.";
  }
  function setSize(x){
    k=x;
    $("num").textContent=x+" / 48";
    $("missing").value=x;
    const denom=choose(N,x),changed=denom-hist[e.who][x];
    $("change").textContent=share(changed/denom);
    $("changeNote").textContent="change the answer";
    $("exact").textContent=`${num(changed)} of ${num(denom)} subsets ${changed===1?"changes":"change"} the answer when exactly ${x} trace${x===1?" is":"s are"} removed uniformly.`;
    plot();
    targets();
  }
  function plot(){
    if(view!=="subsets")return;
    const svg=$("graph"),w=svg.clientWidth,h=svg.clientHeight;
    if(w<80)return;
    const left=44,right=w-12,top=10,bottom=h-28;
    const x=i=>left+(right-left)*i/N,y=p=>bottom-(bottom-top)*p;
    axis={left,right};
    let body="";
    const v=Array.from({length:49},(_,i)=>{
      const tot=choose(N,i);
      const same=hist[e.who][i]/tot;
      const missing=e.who===C?0:hist[C][i]/tot;
      return [0,same,1-missing,1];
    });
    for(const [j,fill] of ["--blue","--red","--grey"].entries()){
      const line=i=>v.map((a,k)=>`${x(k).toFixed(2)},${y(a[i]).toFixed(3)}`);
      body+=`<polygon points="${[...line(j),...line(j+1).reverse()].join(" ")}" fill="var(${fill})"/>`;
    }
    for(const p of [0,.5,1]){
      body+=`<text x="${left-8}" text-anchor="end" y="${y(p)+4}">${p*100}%</text><path d="M${left} ${y(p)} H${right}" stroke="#0b1525" opacity=".25"/>`;
    }
    for(let i=0;i<=N;i+=w<410?12:6)body+=`<text x="${x(i)}" text-anchor="middle" y="${h-6}">${i}</text>`;
    body+=`<path d="M${x(k)} ${top} V${bottom}" stroke="#101115" stroke-width="2"/><circle cx="${x(k)}" cy="${y(v[k][1])}" fill="white" stroke="#101115" stroke-width="2" r="5"/>`;
    svg.innerHTML=body;
    svg.setAttribute("aria-label",`At ${k} deletions, ${share(v[k][1])} retain the same diagnosis.`);
  }
  $("plot").onclick=ev=>{
    if(axis)setSize(Math.min(48,Math.max(0,Math.round(48*(ev.clientX-$("graph").getBoundingClientRect().left-axis.left)/(axis.right-axis.left)))));
  };
  $("missing").oninput=ev=>setSize(Number(ev.target.value));
  $("reset").onclick=()=>select([]);
  async function receipt(save){
    const active=q;
    $("verify").disabled=$("download").disabled=true;
    try{
      const copy=Worlds.census(e.pools);
      Worlds.verifyTargets(e,q,copy);
      const [hash,bin]=await Promise.all([Worlds.checksum(copy),Worlds.frame(profile,q,e)]);
      if(active!==q)return;
      if(hash!==q.checksum)throw Error("Count digest differs.");
      $("receiptFeedback").textContent="All 343 counts and the index match the released digests. Index SHA-256 "+q.index;
      if(save){
        const url=URL.createObjectURL(new Blob([bin],{type:"application/octet-stream"}));
        const a=document.createElement("a");
        a.href=url;a.download=`manyworlds-${study}-${q.id}.mw`;a.click();
        setTimeout(()=>URL.revokeObjectURL(url),3000);
      }
    }catch(ex){
      if(active===q)$("receiptFeedback").textContent="Check failed. "+ex.message;
    }finally{if(active===q)$("verify").disabled=$("download").disabled=false}
  }
  $("verify").onclick=()=>receipt(false);
  $("download").onclick=()=>receipt(true);
  window.addEventListener("resize",plot);

  function repairs(){
    const a=q.arm,t=report.outcomes;
    const original=labels[e.who],drop=service(a.deleted),off=service(a.repair);
    const drift=win(a.repeat)!==e.who;
    jump("Disagreement",repairExample.id);
    jump("Repeat changes",profile.cases.find(x=>win(x.scores)!==win(x.arm.repeat))?.id);
    jump("Two faults",profile.cases.find(x=>x.group==="overlap"&&different(x))?.id);
    $("title").textContent="Does losing evidence look like a repair?";
    $("subhead").textContent="The same 48 request plans ran three times. One run switched off the primary fault.";
    $("explainRepair").textContent="The first three rows are separate executions. The fourth deletes every directly affected trace from the original run.";
    $("arms").innerHTML=[
      ["Original",e.base],["Unchanged repeat",a.repeat],["Fault off",a.repair],["Affected traces removed",a.deleted]
    ].map(([title,scores])=>row(title,service(scores)+" <small>· "+Math.max(...scores)+" points</small>")).join("");
    $("armDecision").innerHTML=`<strong class="${drop!==off?"changed":"original"}">${drop===off?"Same diagnosis":"Different diagnoses"}</strong>`;
    $("armStory").textContent=`Removing ${q.affected.length} traces yields ${drop}. Switching off the fault yields ${off}. `+
      (drift?`The unchanged repeat also moves away from ${original}.`:`The unchanged repeat still selects ${original}.`);
    $("impact").innerHTML=row("Affected trace numbers",pretty(q.affected))+
      row("Errors across affected requests",`${a.errors[0]} original · ${a.errors[1]} repeat · ${a.errors[2]} off`)+
      row("Second programmed fault",a.secondary||"None");
    $("tryAffected").onclick=()=>navigate("subsets","first",q.id,q.affected);
    $("repairTotal").textContent=`Switching off the fault changed the answer in ${t.repair_change} plans. An unchanged repeat changed it in ${t.repeat_change}. Simply deleting the affected observations disagreed with the fault-off answer in ${report.n-t.label_agreement} plans, including ${t.direction_disagreement} in which the two tests disagreed about whether the diagnosis changed at all.`;
  }

  function smallestGroup(){
    return sort(minPath(q.causes.paths,e.who).map(causeId));
  }
  function outages(){
    const g=report.outages;
    jump("Largest gap",g.largest_gap);
    jump("Stable, one outage",g.one_group_flips_stable[0]);
    jump("Control",report.control);
    $("title").textContent="What disappears together?";
    $("subhead").textContent=q.id===extreme?
      "This incident has the largest absolute gap between combined and independent loss at the preset rates.":
      "Test missing routes and batches against independent losses at the same risk per trace.";
    const display=(parent,start,n)=>{
      $(parent).replaceChildren();
      for(let i=start;i<start+n;i++){
        const b=button(i<C?nameCause(i):i-C+1,()=>loss(causes.includes(i)?causes.filter(c=>c!==i):[...causes,i]),$(parent));
        b.dataset.cause=i;
        const ids=Worlds.losses(q,[i]);
        b.title=`${nameCause(i)} · traces ${pretty(ids)||"none"}`;
        b.setAttribute("aria-label",nameCause(i));
      }
    };
    display("routes",0,6);
    display("batches",6,12);
    $("graphDetails").textContent=`The 18 possible causes define 262,144 on or off combinations. The calculation for this window used ${num(q.causes.nodes)} decision nodes. Branches with identical future decisions share work. A separate program checked the answers by trying all combinations.`;
    $("groupTotal").textContent=`Across the 768 injected windows, a single route or batch failure can reverse ${g.one_group_flips_stable.length} of the ${g.stable} diagnoses that survive any two trace losses. At 19% risk per trace, the average chance of changing the answer is ${pct(g.laws.independent.flip/100)} for independent losses and ${pct(g.laws.both.flip/100)} for combined outages. The outage rates are hypothetical.`;
    $("chance").value=10;
    $("conditionalN").value=9;
    dependence();
    risks();
    loss(smallestGroup());
  }
  function dependence(){
    const risk=q.risk;
    $("condition").hidden=$("lowDrop").hidden=$("highDrop").hidden=!risk;
    $("depExample").onclick=()=>navigate("outages","paired",rawId(report.risk.maximum_width_id));
    if(!risk){
      $("dependenceIntro").textContent="The exploratory dependence calculation returned unresolved.";
      $("dependencePlot").replaceChildren();
      $("dependenceResult").textContent="";
      return;
    }
    const d=Number($("conditionalN").value);
    $("conditionalLabel").textContent=d+" / 48";
    const iid=1-Worlds.probabilities(hist,.19)[e.who];
    const under=1-hist[e.who][d]/choose(N,d);
    const bars=[["Lowest",risk.lower.rate,risk.lower.curve[d]],["Independent",iid,under],["Highest",risk.upper.rate,risk.upper.curve[d]]];
    $("dependenceIntro").textContent="Hold each trace’s loss rate at 19% and match the entire distribution of how many go missing under independent loss. Changing which traces disappear together gives this range of reversal probabilities. This separate experiment stays fixed as you adjust the outage rates above.";
    $("dependencePlot").innerHTML=bars.map(([name,rate,v])=>
      '<div><small>'+name+'</small><b>'+share(rate)+'</b><div class="track"><div style="width:'+rate*100+'%"></div></div><p>'+share(v)+' at '+d+' lost</p></div>').join("");
    $("dependenceResult").textContent="The bottom figures condition each distribution on the selected size. The two extremes optimize risk across all sizes together, so the conditional rates can cross. At nine losses the buttons replay one representative of the most probable vote pattern for each extreme.";
    $("lowDrop").onclick=()=>navigate("subsets","paired",q.id,risk.lower.example);
    $("highDrop").onclick=()=>navigate("subsets","paired",q.id,risk.upper.example);
  }
  $("conditionalN").oninput=dependence;
  function risks(){
    const p=Number($("chance").value)/100,m=p*(2-p);
    $("p").textContent=pct(p,0);
    const t=q.causes;
    const risk=(a,rate)=>Math.max(0,Math.min(1,1-Worlds.probabilities(a,rate)[e.who]));
    $("risks").innerHTML=[["Independent traces",hist,m],["Routes",t.route,m],["Batches",t.batch,m],["Routes and batches",t.counts,p]]
      .map(([title,a,rate])=>{
        const prob=risk(a,rate);
        return `<div class="risk"><div class="line"><span>${title}</span><b>${share(prob)}</b></div><div class="track"><div style="width:${100*prob}%"></div></div></div>`;
      }).join("");
    $("riskStory").textContent=`Each trace is at risk from one route and one batch. A ${pct(p,0)} failure rate for each cause gives a ${pct(m)} chance of losing that trace. The other three scenarios use that same ${pct(m)} rate directly.`;
  }
  function loss(list){
    causes=sort(list);
    const mask=Worlds.losses(q,causes);
    const scores=e.scores(mask),current=win(scores);
    const sum=causes.reduce((s,i)=>s+Worlds.losses(q,[i]).length,0);
    const gap=sum-mask.length;
    $("lossTitle").innerHTML=`<strong class="${current!==e.who?"changed":"original"}">${current===e.who?"":labels[e.who]+" → "}${labels[current]}</strong><span>${mask.length} of 48 lost</span>`;
    $("lossNote").textContent=(gap?`${gap} trace${gap===1?" is":"s are"} in both groups and counted once. `:"")+
      (e.who===C?"The starting point is unresolved.":`The smallest reversal takes ${quantity(smallestGroup().length,"cause")} or ${quantity(witness.length,"individual trace")}.`);
    for(const b of all("[data-cause]"))checked(b,causes.includes(Number(b.dataset.cause)));
    $("showLoss").onclick=()=>navigate("subsets","paired",q.id,mask);
  }
  $("none").onclick=()=>loss([]);
  $("minGroup").onclick=()=>loss(smallestGroup());
  $("chance").oninput=risks;

  function results(){
    $("title").textContent="Which evidence survives the budget?";
    $("subhead").textContent="768 injected incidents · A stable failure is a wrong answer that survives any two trace losses.";
    $("truth").textContent=study==="paired"?"Replication · 192 controls":"First study · 576 controls";
    all("[data-amount]").forEach(b=>checked(b,Number(b.dataset.amount)===ceiling));
    const first=study==="first";
    $("compressedPanel").hidden=$("trainingPanel").hidden=first;
    if(!first)extras();
    const list=[
      ["full","Full stream"],["head20","Head 20% probability"],["collector","Collector rule"],
      [first?"raw_certified":"certified","Raw through two"],
      ["uniform_"+ceiling,"Uniform"],["tail_"+ceiling,"Error first"],["unisage_"+ceiling,"UniSage order"],
      ["raw_cap_"+ceiling,"Capped raw"],
      ["votes","Index alone"],["score_"+ceiling,"Index + strength"],["pivotal_"+ceiling,"Index + pivotal"]
    ];
    $("bench").innerHTML=list.map(([key,title])=>{
      const x=report.totals[key];
      const selected=key.startsWith("pivotal");
      return `<tr${selected?' class="marked"':""}>`+
        cell("Policy",title)+cell("Correct",x.correct)+cell("Bytes kept",pct(x.share/100))+
        cell("Raw recall",pct(x.recall/100,1))+cell("Stable correct",x.stable_correct)+
        cell("Stable failures",x.stable_wrong)+cell("Changed labels",num(x.changed??x.changes))+
        cell("Verify µs",x.time_us.direct_dense.p50.toFixed(3))+"</tr>";
    }).join("");
    const rows=first?[[report.chosen,"Converted deployment"],["frontier","Residual fit"],["scratch","From scratch"],["v2","Version 2"]]:
      [[report.chosen,"Matched deployment"],["clock-repeat","Repeat fit"],["clock-rule","Timing rule"],["first","First study weights"],["v2","Version 2"]];
    $("models").innerHTML=rows.map(([key,title])=>{
      const x=report.models[key];
      return row(title,`${x.correct} right · ${x.stable_wrong} stable errors`);
    }).join("");
    $("studyNote").textContent=first?
      "The conversion lost accuracy against version 2. This first study became development data for the replication.":
      "The simpler timing rule got more answers right than the matched fit. The deployed model was chosen before this cohort was collected.";
    $("triage").innerHTML=[["always","Any supported"],["stable","Stable only"],["local","Local features"],["spectrum","With deletion counts"]].map(([key,title])=>{
      const a=report.gates[key];
      return row(title,`${a.correct}/${a.accepted} right · ${a.control_calls}/${a.controls} false calls`);
    }).join("");
    $("triageNote").textContent="The first fraction is correct calls among those issued. Withheld calls receive zero credit. False calls occur on controls with no injected fault.";
  }
  function extras(){
    const rows=[["uniform","Uniform"],["tail","Error first"],["unisage","UniSage order"],
                ["pivotal","Raw pivotal"],["index","Index + full IDs"],["sparse","Index + sparse IDs"]];
    $("capLabel").textContent=ceiling+"% compressed ceiling";
    const v=report.sparse.policies[ceiling];
    $("compressedSummary").textContent="With sparse IDs, "+num(v.bytes)+" of "+num(report.sparse.denominator)+
      " bytes preserved every score and kept "+num(v.injected)+" of "+num(report.sparse.primary)+" affected traces in full.";
    $("compressed").innerHTML=rows.map(([name,title])=>{
      const x=name==="sparse"?v:report.compressed.policies[name+"_"+ceiling];
      return '<tr'+(name==="sparse"?' class="marked"':"")+'>'+cell("Policy",title)+
        cell("Completed",x.completed)+cell("Correct",x.correct??0)+
        cell("Bytes kept",x.share===null?"–":pct(x.share/100))+
        cell("Raw recall",pct(x.recall/100,1))+cell("Stable failures",x.stable_wrong??"–")+
        cell("Changed labels",x.completed?num(x.changed??0):"–")+"</tr>";
    }).join("");
    $("workComparison").innerHTML=[["state","Training with a state cost"],["accuracy","Same fit with no state cost"],
      ["timing_rule","Simple timing rule"],["paired","Matched deployment"]].map(([name,title])=>{
        const x=report.costs[name];
        return row(title,x.correct+" right · "+x.stable_wrong+" stable errors · "+num(x.work)+" states · "+x.count_us.p50.toFixed(2)+" µs");
    }).join("");
  }
  for(const b of all("[data-amount]"))b.onclick=()=>{ceiling=Number(b.dataset.amount);results()};
  window.addEventListener("hashchange",load);
  load();
})();
