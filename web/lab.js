"use strict";
const get=id=>document.getElementById(id);
const {model,cases,stats,results,example,outcomes,selections}=JSON.parse(get("capture").textContent);
const {winner,insist,equal}=Evidence,names=model.services;
const fmt=x=>x.toLocaleString("en-US"),pad=i=>String(i+1).padStart(2,"0");
const pct=(x,n)=>(100*x/n).toFixed(1)+"%";
const signed=x=>x===0?"0":(x<0?"−":"+")+fmt(Math.abs(x));
const pin=(button,on)=>button.setAttribute("aria-pressed",String(on));
const groupName={ordinary:"Ordinary",shift:"Shifted",overlap:"Two faults",loss:"Missing signals"};
const fault={wait:"delay",retry:"retry",reject:"rejection",compute:"CPU load",scan:"database scan"};
const modeName=["latency","warning","failure"];
const exampleIndex=cases.findIndex(c=>c.key===example);
const firstError=cases.findIndex(c=>c.key===stats.stable_error_cases[0]);
const firstStable=cases.findIndex(c=>c.key===stats.first_stable_correct);
const n=48,maskKey=d=>d.length===2?d[1]*n+d[0]:d.length?d[0]*(n+1):-1;
const fact=(a,b)=>'<div class="metric"><span>'+a+'</span><strong>'+b+'</strong></div>';
let current,index,engine,lead,base,keep,deleted=[],archived=false,view="",grid=new Map(),focus=-1,hover=null,cap="20";
let inspected=null,requestedPolicy=null;
const map=get("matrix"),ctx=map.getContext("2d"),origin=32,step=10;
const option=(select,value,label)=>select.add(new Option(label,String(value)));
for(const [i,c] of cases.entries()){
  const state=c.single?"single":c.pairs?"pair":c.truth===c.proof.diagnosis?"stable":"stable error";
  option(get("window"),i,c.key.slice(5)+" · "+groupName[c.group]+" · "+state);
}
for(const id of ["first","second"]){
  option(get(id),-1,"None");
  for(let i=0;i<n;i++)option(get(id),i,"Trace "+pad(i));
}
function report(error){
  get("problem").hidden=false;
  get("problem").textContent="Replay check failed. "+error.message;
}
function route(panel,i=index){
  if(panel==="results")return "#results";
  return "#"+panel+"/"+cases[i].key.slice(5);
}
function go(panel,i=index){
  const next=route(panel,i);
  if(location.hash!==next){
    try{history.pushState(null,"",next)}
    catch{location.hash=next}
  }
  show(panel,i);
}
function navigate(){
  const hash=location.hash;
  if(/^#test-\d{4}$/.test(hash)&&location.protocol!=="file:"){
    location.replace("v1.html"+hash);return;
  }
  const m=hash.match(/^#(case|archive|proof)\/(\d{4})$/);
  const link=hash.match(/^#results\/([a-z0-9_]+)\/(\d{4})$/);
  if(link&&Object.hasOwn(selections,link[1])&&cases[+link[2]]){
    requestedPolicy=link[1];
    inspected=+link[2];
    cap=requestedPolicy.match(/_(equal|10|20|30)$/)?.[1]||"20";
    get("traffic").value="all";
    show("results",inspected);
    get("comparison").scrollIntoView({block:"center"});
    return;
  }
  if(hash==="#results")show("results",index??exampleIndex);
  else if(m&&cases[+m[2]])show(m[1],+m[2]);
  else show("case",exampleIndex);
}
function show(panel,i){
  try{
    for(const sect of document.querySelectorAll("[data-view]"))sect.hidden=sect.dataset.view!==panel;
    for(const b of document.querySelectorAll("[data-panel]"))pin(b,b.dataset.panel===panel);
    get("pick").hidden=panel==="results";
    const fromResults=view==="results"&&panel==="case";
    view=panel;
    if(i!==index||fromResults)load(i);
    render();
    window.scrollTo(0,0);
  }catch(e){report(e);throw e}
}
function margin(z){
  return z[lead]-Math.max(...z.filter((v,j)=>j!==lead));
}
function load(i){
  index=i;current=cases[index];archived=false;hover=null;
  keep=new Set(current.receipt.kept);
  get("window").value=String(i);
  get("prev").disabled=!i;get("next").disabled=i===cases.length-1;
  get("stored").checked=false;
  pin(get("unique"),i===exampleIndex);pin(get("stable"),i===firstStable);pin(get("mistake"),i===firstError);
  get("openArchive").href=route("archive",i);
  engine=Evidence.plan(model,current.records);
  base=engine.scores();lead=winner(base);
  insist(equal(base,current.proof.scores)&&names[lead]===current.proof.diagnosis,"Base scores differ");
  grid.clear();
  let one=0,two=0,min=Infinity;
  Evidence.eachMask(n,d=>{
    if(!d.length)return;
    const z=engine.scores(d),small=engine.scores(d,keep),w=winner(z);
    insist(w===winner(small)&&(!z[w]||small[w]>0),"A label changed in the archive");
    const gap=margin(z),changed=w!==lead;
    if(d.length===1)min=Math.min(min,gap);
    if(changed){if(d.length===1)one++;else two++}
    grid.set(maskKey(d),{d,z,gap,changed});
  });
  insist(one===current.single&&two===current.pairs,"Reversal counts differ");
  const cut=current.proof.deleted.map(t=>current.records.findIndex(r=>r[0]===t)).sort((a,b)=>a-b);
  insist(cut.length===(one?1:two?2:0)&&(!cut.length||equal(grid.get(maskKey(cut)).z,current.proof.after_scores)),"Minimum witness differs");
  deleted=cut;
  const wrong=names[lead]!==current.truth;
  get("finding").textContent=one?"One trace can change the diagnosis":two?
    (two===1?"One pair changes the diagnosis":"Two deletions change the diagnosis"):
    (wrong?"Stable through two deletions, but wrong":"Stable through two deletions");
  get("description").textContent=one?one+" of 48 single deletions change the original "+names[lead]+" diagnosis.":
    two?"Every single deletion keeps "+names[lead]+" first. The smallest remaining lead is "+fmt(min)+" points.":
    "All 1,176 deletions preserve "+names[lead]+". The injected fault was in "+current.truth+".";
  get("flips").textContent=fmt(two)+" / 1,128";
  get("flip-label").textContent=two===1?"pair changes the answer":"pairs change the answer";
  get("held").textContent=(n-one)+" / 48 singles hold";
  get("stepLabel").textContent="Full-stream lead for "+names[lead]+" in points";
  const steps=get("steps");
  steps.replaceChildren();
  function add(name,d){
    const btn=document.createElement("button"),z=engine.scores(d);
    btn.dataset.mask=String(maskKey(d));
    btn.innerHTML=name+'<b>'+signed(margin(z))+'</b>';
    btn.title="Full-stream "+names[lead]+" margin in points";
    if(winner(z)!==lead)btn.classList.add("changed");
    btn.onclick=()=>change(d);
    steps.append(btn);
  }
  add("No loss",[]);
  if(cut.length===2){
    add("Only "+pad(cut[0]),[cut[0]]);add("Only "+pad(cut[1]),[cut[1]]);add("Both",cut);
  }else if(cut.length)add("Remove "+pad(cut[0]),cut);
  else add("Closest margin",[...grid.values()].sort((a,b)=>a.gap-b.gap)[0].d);
  const size=totalBytes();
  get("saveTitle").textContent="Keep "+keep.size+" of 48 traces for the same diagnosis in every case";
  get("saveText").textContent=fmt(current.receipt.bytes)+" of "+fmt(size)+" bytes. The label holds after any partial restoration and up to two deletions.";
  get("proofTitle").textContent=cut.length?"Check the minimum reversal":"Check stability through two deletions";
  get("proofQuestion").textContent=cut.length?"Is the reversal minimum?":"How many deletions were checked?";
  get("minimum").textContent=cut.length?
    "Removing "+cut.map(pad).join(" and ")+" changes "+names[lead]+" to "+current.proof.after+". No smaller removal changes the winner.":
    "There is no reversal through two deletions. This does not establish correctness.";
  get("proofSteps").innerHTML=fact("Single reversals",fmt(one)+" / 48")+fact("Pair reversals",fmt(two)+" / 1,128")+fact("Certified safe through",current.proof.certified_through);
  get("missing").textContent="The archive retains "+keep.size+" traces. It preserves each winning label even if any subset of the omitted traces returns.";
  get("receiptFacts").innerHTML=fact("Input bytes",fmt(size))+fact("Minimum bytes",fmt(current.receipt.bytes))+fact("Verified omissions",fmt(current.receipt.obstructions.length));
  get("sha").textContent=current.check;
  get("cert").textContent=JSON.stringify(current.proof,null,2);
  get("price").textContent=JSON.stringify(current.receipt,null,2);
  get("verified").textContent=get("verifiedPrice").textContent="";
}
function totalBytes(){
  return current.records.reduce((s,r)=>s+r[3],0);
}
function change(d){
  deleted=[...new Set(d.filter(i=>i>=0&&i<n))].sort((a,b)=>a-b).slice(0,2);
  hover=null;
  render();
}
function render(){
  if(view==="results"){compare();return}
  if(view==="archive"){archive();return}
  if(view!=="case")return;
  const chosen=archived?keep:null;
  const z=engine.scores(deleted,chosen),originScores=engine.scores([],chosen);
  const w=winner(z),order=z.map((_,i)=>i).sort((a,b)=>z[b]-z[a]||a-b);
  const gap=z[w]-z[order[1]],diff=w!==lead;
  const partial=keep.size!==current.receipt.kept.length;
  pin(get("full"),!archived);pin(get("subset"),archived);
  get("subset").textContent=partial?"Restored set":"Archive";
  const active=deleted.filter(i=>!chosen||chosen.has(i)).length;
  get("source").textContent=(archived?keep.size:48)+" traces · "+active+" removed";
  get("outcome").innerHTML=diff?names[lead]+'<span>→</span><strong class="signal">'+names[w]+'</strong>':names[lead];
  get("margin").textContent=gap?names[w]+" leads "+names[order[1]]+" by "+fmt(gap)+" points":
    "Tied with "+names[order[1]]+". The first service in model order wins.";
  get("first").value=String(deleted[0]??-1);get("second").value=String(deleted[1]??-1);
  get("reset").disabled=!deleted.length;
  for(const b of get("steps").children)pin(b,+b.dataset.mask===maskKey(deleted));
  get("scores").innerHTML='<div class="score"><span>Service</span><span></span><span>Score</span><span>Change</span></div>'+
    order.map(i=>{
      const scale=Math.max(...originScores,1);
      return '<div class="score '+(i===w?"best ":"")+(diff?"changed":"")+'"><em>'+names[i]+'</em>'+
        '<div class="track"><i style="width:'+100*z[i]/scale+'%"></i>'+
        (originScores[i]?'<b style="left:'+100*originScores[i]/scale+'%"></b>':'')+
        '</div><span>'+fmt(z[i])+'</span><span>'+signed(z[i]-originScores[i])+'</span></div>';
    }).join("");
  get("truth").innerHTML='<strong>'+current.truth+'</strong> · '+fault[current.mode]+' · '+
    (current.truth===names[w]&&z[w]>0?"correct":'<span class="signal">incorrect</span>')+
    (active<deleted.length?'<p>Some removed traces were already absent.</p>':'');
  draw();
}
function draw(){
  ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,528,528);
  focus=hover??maskKey(deleted);
  const extent=Math.max(1,margin(base));
  for(const [k,item] of grid){
    const x=origin+(k%n)*step,y=origin+Math.floor(k/n)*step;
    if(item.changed){
      ctx.fillStyle="#ff788a";
      ctx.beginPath();ctx.moveTo(x+4,y-1);ctx.lineTo(x+9,y+4);ctx.lineTo(x+4,y+9);ctx.lineTo(x-1,y+4);ctx.fill();
    }else{
      const v=Math.round(174-101*Math.min(1,Math.max(0,item.gap/extent)))+(x===y?20:0);
      ctx.fillStyle="rgb("+v+","+(v+3)+","+(v+12)+")";
      ctx.fillRect(x,y,8,8);
    }
  }
  const a=Math.floor(focus/n),b=focus%n;
  ctx.font=(map.offsetWidth>400?"13px":"17px")+' "Public Sans", sans-serif';ctx.textBaseline="middle";
  for(const side of [0,1]){
    const active=side?a:b;
    for(let i=0;i<n;i++){
      if(i!==active&&((i!==0&&(i+1)%8!==0)||(active>=0&&Math.abs(i-active)<3)))continue;
      ctx.fillStyle=i===active?"#afd1ff":"#bbc0ca";ctx.textAlign=side?"right":"center";
      const v=origin+i*step+4;
      ctx.fillText(pad(i),side?22:v,side?v:16);
    }
  }
  if(focus>=0){
    const x=origin+b*step+4,y=origin+a*step+4;
    ctx.lineWidth=1.5;ctx.strokeStyle="#85baff";ctx.beginPath();
    ctx.moveTo(x,24);ctx.lineTo(x,y-8);ctx.moveTo(25,y);ctx.lineTo(x-8,y);ctx.stroke();
    ctx.lineWidth=2;ctx.strokeStyle="#fff";ctx.strokeRect(x-7,y-7,14,14);
    const item=grid.get(focus);
    get("hover").textContent=(hover!==null?"Preview ":"Removed ")+item.d.map(pad).join(" + ")+"  /  "+names[lead]+" margin "+signed(item.gap);
  }else get("hover").textContent="Diagonal cells remove one trace";
}
function cell(e){
  const box=map.getBoundingClientRect(),side=v=>Math.floor((v*528-origin)/step);
  const a=side((e.clientY-box.top)/box.height),b=side((e.clientX-box.left)/box.width);
  return a>=0&&a<n&&b>=0&&b<=a?a*n+b:null;
}
map.onpointermove=e=>{if(e.pointerType!=="touch"&&hover!==cell(e)){hover=cell(e);draw()}};
map.onpointerleave=()=>{hover=null;draw()};
map.onclick=e=>{const k=cell(e);if(k!==null)change(grid.get(k).d)};
get("first").onchange=get("second").onchange=()=>change([+get("first").value,+get("second").value]);
get("reset").onclick=()=>change([]);
get("full").onclick=()=>{archived=false;render()};
get("subset").onclick=()=>{archived=true;render()};
get("prev").onclick=()=>go(view,index-1);
get("next").onclick=()=>go(view,index+1);
get("unique").onclick=()=>{load(exampleIndex);go("case",exampleIndex)};
get("stable").onclick=()=>{load(firstStable);go("case",firstStable)};
get("mistake").onclick=()=>{load(firstError);go("case",firstError)};
get("window").onchange=()=>go(view,+get("window").value);
get("openArchive").onclick=e=>{e.preventDefault();go("archive")};
get("return").onclick=()=>{archived=true;go("case")};
window.onpopstate=navigate;
document.fonts.ready.then(()=>{if(view==="case"&&engine)draw()});
window.onresize=()=>{if(view==="case"&&engine)draw()};
for(const b of document.querySelectorAll("[data-panel]"))b.onclick=()=>go(b.dataset.panel);
function archive(){
  const q=current.receipt,original=new Set(q.kept);
  const u=engine.scores(deleted),v=engine.scores(deleted,keep);
  const total=totalBytes(),size=[...keep].reduce((s,i)=>s+current.records[i][3],0);
  insist(winner(u)===winner(v),"Restored label mismatch");
  get("archiveTitle").textContent=fmt(q.bytes)+" bytes is the minimum";
  get("archiveMessage").textContent=q.kept.length+" whole traces preserve all 1,177 decisions, including after partial restoration.";
  get("restored").textContent=(keep.size-original.size)+" added";
  get("heldBytes").textContent=fmt(size)+" bytes · "+pct(size,total);
  get("totalMeter").style.width=(100*size/total)+"%";
  get("minMeter").style.width=(100*q.bytes/total)+"%";
  get("priceNote").textContent="Original "+fmt(total)+" bytes. A strikethrough marks a selected deletion.";
  get("only").disabled=keep.size===original.size;
  get("every").disabled=keep.size===n;
  get("cells").innerHTML=current.records.map((r,i)=>
    '<button data-slot="'+i+'" class="'+(deleted.includes(i)?"cut":"")+'" aria-pressed="'+keep.has(i)+'" '+
    (original.has(i)?"disabled ":"")+'title="Trace '+pad(i)+' · '+fmt(r[3])+' bytes" aria-label="'+
    (original.has(i)?"Stored ":keep.has(i)?"Omit ":"Add ")+'trace '+pad(i)+'">'+pad(i)+'</button>').join("");
  get("arcDrop").textContent=deleted.length?"Remove "+deleted.map(pad).join(" + "):"No deletions";
  get("arcResult").textContent=names[winner(v)];
  get("arcStatus").textContent="Same label as the full stream after this deletion set. "+keep.size+" traces are stored.";
  get("arcScores").innerHTML=fact("Service","Full / current score")+names.map((s,i)=>fact(s,fmt(u[i])+" / "+fmt(v[i]))).join("");
  get("leadVote").textContent=names[lead]+" vote";
  get("ledgerText").textContent=deleted.length?"Removing "+deleted.map(pad).join(" + ")+". Undo a deletion to replace it.":"Choose up to two deletions.";
  get("rows").innerHTML=current.records.map((r,i)=>{
    if(get("stored").checked&&!original.has(i))return "";
    const [h,value]=engine.votes[i][lead],d=deleted.includes(i);
    const state=original.has(i)?"Minimum":keep.has(i)?"Restored":"Omitted";
    return '<tr class="'+(d?"picked":"")+'"><td title="'+r[0]+'">'+pad(i)+'</td><td>'+r[1]+'</td><td>'+
      fmt(Math.round(r[2]/1000))+' µs</td><td>'+r[4]+'</td><td>'+fmt(r[3])+'</td><td>'+fmt(value)+
      '</td><td>'+(value?modeName[h]:"–")+'</td><td>'+state+'</td><td><button data-drop="'+i+'" '+
      (!d&&deleted.length===2?"disabled":"")+'>'+(d?"Undo":"Remove")+'</button></td></tr>';
  }).join("");
}
get("cells").onclick=e=>{
  const b=e.target.closest("[data-slot]");if(!b||b.disabled)return;
  const i=+b.dataset.slot;
  if(keep.has(i))keep.delete(i);else keep.add(i);
  archive();get("cells").children[i].focus({preventScroll:true});
};
get("only").onclick=()=>{keep=new Set(current.receipt.kept);archive()};
get("every").onclick=()=>{keep=new Set(current.records.map((_,i)=>i));archive()};
get("stored").onchange=archive;
get("rows").onclick=e=>{
  const b=e.target.closest("[data-drop]");if(!b)return;
  const i=+b.dataset.drop;
  change(deleted.includes(i)?deleted.filter(x=>x!==i):[...deleted,i]);
  get("rows").querySelector('[data-drop="'+i+'"]').focus({preventScroll:true});
};
get("receipt").onclick=()=>{
  try{
    const count=Evidence.receipt(current,engine.scores);
    get("verifiedPrice").textContent=fmt(count)+" omissions checked. At least "+fmt(current.receipt.bytes)+" bytes are necessary.";
  }catch(e){report(e)}
};
get("check").onclick=async()=>{
  const target=current;
  get("verified").textContent="Recomputing…";
  try{
    const values=[];
    Evidence.eachMask(n,d=>values.push(...Evidence.fresh(model,target.records,d)));
    const buf=new DataView(new ArrayBuffer(4*values.length));
    values.forEach((v,i)=>buf.setInt32(4*i,v,true));
    const digest=await crypto.subtle.digest("SHA-256",buf.buffer);
    const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
    if(current!==target)return;
    get("verified").textContent=hex===target.check?"7,062 scores match across 1,177 states.":"Score digest mismatch. Check the raw records.";
  }catch(e){get("verified").textContent="Use HTTPS for the digest check, or run check_v2.py locally."}
};
function compare(){
  const split=get("traffic").value,report=results[split],all=report.methods;
  const keys=[["full","Full telemetry"],["archive","Minimum archive"],["all_scores","All scores"],["collector","Collector rule"],["head20","Head at 20%"]];
  if(cap!=="equal")keys.push(["mw_"+cap,"Manyworlds cap"]);
  keys.push(["tail_"+cap,"Error first"],["uniform_"+cap,"Uniform"],["unisage_"+cap,"UniSage adapter"]);
  for(const b of document.querySelectorAll("[data-cap]"))pin(b,b.dataset.cap===cap);
  get("benchLead").textContent=fmt(report.n)+" later incidents · "+fmt(report.bytes)+" original OTLP bytes";
  get("bench").innerHTML=keys.map(([id,name])=>{
    const r=all[id],highlight=id==="archive"||id==="mw_"+cap;
    const fields=[["Correct",fmt(r.correct)+'<span class="rate">'+pct(r.correct,report.n)+'</span>'],["Bytes kept",r.percent.toFixed(2)+"%"],
      ["Stable correct",r.stable_correct],["Stable failures",r.stable_wrong],["Verify µs",r.cost.toFixed(2)],
      ["Selection ms",r.select===0?"0":r.select<10?"<0.01":fmt(+(r.select/1000).toFixed(2))]];
    return '<tr class="'+(highlight?"highlight":"")+'"><td>'+name+'</td>'+
      fields.map(([label,val])=>'<td data-label="'+label+'">'+val+'</td>').join("")+'</tr>';
  }).join("");
  const chosen=requestedPolicy||get("policy").value||"mw_20";
  requestedPolicy=null;
  get("policy").replaceChildren();
  for(const [key,title] of keys)option(get("policy"),key,policyTitle(key,title));
  const prefix=chosen.replace(/_(equal|10|20|30)$/,"");
  if(keys.some(([k])=>k===chosen))get("policy").value=chosen;
  else if(keys.some(([k])=>k===prefix+"_"+cap))get("policy").value=prefix+"_"+cap;
  else get("policy").value=prefix==="mw"?"archive":"full";
  atlas();
  get("budgetNote").textContent=cap==="equal"?"The three capped alternatives each receive exactly the bytes used by the minimum archive in that incident.":
    "The last four rows each have a "+cap+"% ceiling per incident. Full, archive, all scores, Collector and head are uncapped.";
  get("models").innerHTML=[["joint","Manyworlds 2"],["erm","Accuracy only"],["pooled","One pool"],["v1","Manyworlds 1"]]
    .map(([id,label])=>fact(label,fmt(report.models[id].correct)+" / "+fmt(report.n))).join("");
  const errors=cases.filter(q=>(split==="all"||q.group===split)&&stats.stable_error_cases.includes(q.key));
  get("failedText").textContent=errors.length+" of "+fmt(report.n)+" full-stream diagnoses were stable and incorrect.";
  get("failures").replaceChildren();
  for(const c of errors){
    const btn=document.createElement("button");btn.textContent="Case "+c.key.slice(5);
    btn.onclick=()=>go("case",cases.indexOf(c));
    get("failures").append(btn);
  }
}
const stateLabel=["correct, reversible","stable correct","failure, reversible","stable failure"];
function policyTitle(key,title){
  if(!/_(10|20|30|equal)$/.test(key))return title;
  return title+" · "+(cap==="equal"?"matched bytes":cap+"%");
}
function inspectCase(i,bringIntoView=false){
  inspected=i;
  const select=get("policy"),key=select.value,q=cases[i],scores=Evidence.plan(model,q.records).scores;
  const z=Evidence.inspect(q,scores,selections[key],i);
  const expected=+outcomes[key][i],correct=z.base[z.label]>0&&names[z.label]===q.truth;
  insist((correct?0:2)+(z.depth===3?1:0)===expected,"Retained outcome differs");
  const original=scores(),total=q.records.reduce((s,r)=>s+r[3],0);
  const selected=get("atlas").querySelector('[data-case="'+i+'"]');
  const old=get("atlas").querySelector('[aria-pressed="true"]');
  if(old)pin(old,false);
  const stop=get("atlas").querySelector('[tabindex="0"]');
  if(stop)stop.tabIndex=-1;
  pin(selected,true);selected.tabIndex=0;
  get("comparisonTitle").textContent="Incident "+q.key.slice(5)+" · Injected fault in "+q.truth;
  get("inspectFull").href=route("case",i);
  get("inspectFull").onclick=e=>{if(!e.metaKey&&!e.ctrlKey&&!e.shiftKey){e.preventDefault();go("case",i)}};
  function column(id,title,values,count,bytes,bin){
    const w=winner(values),unit=get(id);
    unit.dataset.failure=String(bin>=2);
    const verdict=values[w]===0?"No positive evidence":names[w]+" · "+fmt(values[w])+" points";
    unit.innerHTML="<span>"+title+"</span><strong>"+verdict+"</strong><span>"+count+
      " traces · "+fmt(bytes)+" bytes · "+stateLabel[bin]+"</span>";
  }
  column("originalReport","Full telemetry",original,n,total,+outcomes.full[i]);
  column("retainedReport",select.selectedOptions[0].textContent,z.base,z.keep.size,z.bytes,expected);
  const changed=z.changes.reduce((a,b)=>a+b);
  let note="All 1,177 labels agree across the original window and its single and double deletions.";
  if(changed){
    const {d,a,b}=z.first;
    const where=d.length?"after removing "+(d.length===1?"trace ":"traces ")+d.map(pad).join(" and "):"before any deletion";
    note=fmt(changed)+" of 1,177 labels differ. The first difference is "+where+
      ". Full telemetry gives "+names[a]+" and the selected policy gives "+names[b]+".";
  }
  if(expected===3&&outcomes.full[i]!=="3")note+=" Retention introduced a stable failure.";
  if(!z.base[z.label])note+=" The tie rule selects "+names[z.label]+" at zero points. It earns no credit.";
  get("comparisonNote").textContent=note;
  get("retainedTitle").textContent="Retained trace numbers ("+z.keep.size+")";
  get("retainedNumbers").textContent=Array.from(z.keep,pad).join(" · ")||"None";
  if(bringIntoView){
    try{history.replaceState(null,"","#results/"+key+"/"+q.key.slice(5))}catch{}
    get("comparison").scrollIntoView({block:"nearest"});
  }
}
function atlas(){
  const split=get("traffic").value,policy=get("policy").value,bins=outcomes[policy];
  const report=results[split].methods[policy];
  const order=cases.map((_,i)=>i).filter(i=>split==="all"||cases[i].group===split);
  const area=get("atlas");
  const introduced=order.filter(i=>bins[i]==="3"&&outcomes.full[i]!=="3");
  get("atlasNote").textContent=fmt(report.correct)+" correct · "+fmt(report.stable_wrong)+
    " stable failures · "+introduced.length+" new relative to full telemetry. Select any mark to compare.";
  get("nextFailure").hidden=!introduced.length;
  get("nextFailure").textContent=introduced.length===1?"Show new stable failure":"Next new stable failure";
  get("nextFailure").onclick=()=>inspectCase(introduced.find(i=>i>inspected)??introduced[0],true);
  area.innerHTML=order.map(i=>{
    const label=cases[i].key.slice(5)+" · "+groupName[cases[i].group]+" · "+stateLabel[+bins[i]];
    return '<button aria-label="Incident '+label+'" title="'+label+'" tabindex="-1" aria-pressed="false"'+
      ' data-case="'+i+'"><b class="dot d'+bins[i]+'"></b></button>';
  }).join("");
  get("atlasHover").textContent="Original collection order · One mark per incident";
  inspectCase(order.includes(inspected)?inspected:order.includes(index)?index:order[0]);
  if(location.hash.startsWith("#results/")){
    try{history.replaceState(null,"","#results/"+policy+"/"+cases[inspected].key.slice(5))}catch{}
  }
}
get("policy").onchange=atlas;
get("atlas").onclick=e=>{
  const b=e.target.closest("button");
  if(b)inspectCase(+b.dataset.case,true);
};
get("atlas").onmouseover=get("atlas").onfocusin=e=>{
  const b=e.target.closest("button");
  if(b)get("atlasHover").textContent="Incident "+b.title;
};
get("atlas").onkeydown=e=>{
  const target=e.target.closest("button");if(!target)return;
  const width=getComputedStyle(get("atlas")).gridTemplateColumns.split(" ").length;
  const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-width,ArrowDown:width}[e.key];
  if(!delta)return;
  e.preventDefault();
  const nodes=Array.from(get("atlas").children),pos=nodes.indexOf(target)+delta;
  if(!nodes[pos])return;
  target.tabIndex=-1;nodes[pos].tabIndex=0;nodes[pos].focus();
};
get("traffic").onchange=compare;
for(const b of document.querySelectorAll("[data-cap]"))b.onclick=()=>{cap=b.dataset.cap;compare()};
navigate();
