"use strict";
const $ = id => document.getElementById(id);
const {model,cases,comparisons} = JSON.parse($("capture").textContent);
const names=model.services;
const fmt=x=>x.toLocaleString("en-US");
const signed=x=>(x>0?"+":x<0?"−":"")+fmt(Math.abs(x));
const pad=i=>String(i+1).padStart(2,"0");
const labels={compute:"CPU load",scan:"database scan",wait:"delay",reject:"rejection",retry:"retry"};
const win=z=>z.indexOf(Math.max(...z));
const same=(a,b)=>a.length===b.length && a.every((x,i)=>x===b[i]);
const checked=(ok,why)=>{if(!ok)throw new Error(why)};
const pin=(button,value)=>button.setAttribute("aria-pressed",String(value));
const code=(a,b)=>a*1000+b;
const pos=d=> d.length===2 ? code(d[1],d[0]) : d.length ? code(d[0],d[0]) : -1;
let current,ballots,full,lead,mask=[],compressed=false,cache,focused,signal,view="replay",hot=null;
const num=48;
const c0=cases.findIndex(x=>x.key==="test-0017");
const bad=cases.findIndex(x=>x.proof.status==="stable" && x.proof.diagnosis!==x.truth);
const safe=cases.findIndex(x=>x.proof.status==="stable" && x.proof.diagnosis===x.truth);
const pairs=num*(num-1)/2;
const mark=document.querySelector(".mark").cloneNode(true);
document.querySelector(".name").prepend(mark);
$("scope").textContent=fmt(cases.length)+" measured incidents · Local fault injection · Two-trace budget";
for(const [i,c] of cases.entries()){
  let label=c.key.slice(5)+" · "+c.truth+" · "+(c.proof.status==="stable"?(c.truth===c.proof.diagnosis?"stable":"stable error"):c.proof.delete.length===1?"single":"pair");
  $("choose").add(new Option(label,String(i)));
}
for(const id of ["a","b"]){
  $(id).add(new Option("None","-1"));
  for(let i=0;i<num;i++)$(id).add(new Option("Trace "+pad(i),String(i)));
}

// In the static demo, the raw time difference replaces the two epoch stamps.
// Every other model input comes from the compact status and severity fields.
const encode=row=>voteVector(model,row);
const score=(rows,d,retain=false)=>pool(model,rows,d,retain?current.keep:null);
function margin(values){
  return values[lead]-Math.max(...values.filter((v,c)=>c!==lead));
}
function load(i){
  current=cases[i];mask=[];compressed=false;hot=null;
  $("choose").value=String(i);
  pin($("pairCase"),i===c0);pin($("badCase"),i===bad);pin($("safeCase"),i===safe);
  checked(current.records.length===num,"Unexpected trace count");
  ballots=current.records.map(encode);
  full=score(ballots,[]);lead=win(full);
  checked(same(full,current.proof.scores),"Base scores differ");
  cache=new Map();
  let one=0,two=0;
  let minGap=Infinity;
  for(let a=0;a<num;a++) for(let b=0;b<=a;b++){
    const d=a===b?[a]:[b,a];
    const z=score(ballots,d);
    const other=score(ballots,d,true);
    checked(win(z)===win(other),"Archive changed a label");
    cache.set(code(a,b),{d,z,other,gap:margin(z),changed:win(z)!==lead});
    if(a===b)minGap=Math.min(minGap,margin(z));
    if(win(z)!==lead){if(a===b)one++;else two++}
  }
  checked(cache.size===pairs+num,"Incomplete comparison");
  signal=current.proof.delete.map(id=>current.records.findIndex(row=>row[0]===id)).sort((a,b)=>a-b);
  checked(signal.length===(one?1:two?2:0),"Minimum differs from proof");
  if(signal.length)checked(same(cache.get(pos(signal)).z,current.proof.after_scores),"Witness differs from proof");
  $("pairCount").textContent=fmt(two)+" / "+fmt(pairs);
  $("pairLabel").textContent=two===1?"pair flips the answer":"pairs flip the answer";
  $("singleCount").textContent=fmt(num-one)+" / "+num+" singles hold";
  $("title").textContent=one?"A single trace can change the answer":two?(two===1?"One pair changes the answer":"Two deletions change the answer"):
    (names[lead]===current.truth?"Stable through two deletions":"Stable, but wrong");
  $("finding").textContent=one?fmt(one)+" of "+num+" single deletions change the "+names[lead]+" diagnosis":
    two?"Every single deletion keeps "+names[lead]+" ahead. The smallest remaining lead is "+fmt(minGap)+" points.":
    names[lead]===current.truth?"All "+fmt(cache.size)+" deletions preserve the correct "+names[lead]+" diagnosis":
    "Every deletion preserves "+names[lead]+". The injected fault was in "+current.truth+".";
  $("voteTitle").textContent=names[lead]+" votes";
  $("proofText").textContent=JSON.stringify(current.proof,null,2);
  $("sha").textContent=current.check;
  $("result").textContent="The verification record covers the full stream";
  const bytes=current.records.reduce((t,x)=>t+x[3],0);
  const saved=current.keep.reduce((t,j)=>t+current.records[j][3],0);
  $("archiveTitle").textContent="Same answers with "+current.keep.length+" of "+num+" traces";
  $("archiveNote").textContent=fmt(saved)+" of "+fmt(bytes)+" OTLP bytes retained. All "+fmt(cache.size+1)+" winning labels match. Other scores may change.";
  const presets=$("preset");
  presets.replaceChildren();
  const add=(text,drop)=>{
    const el=document.createElement("button");
    el.textContent=text;el.dataset.target=String(pos(drop));el.onclick=()=>change(drop);
    presets.append(el);
  };
  if(signal.length===2){
    add("Only "+pad(signal[0]),[signal[0]]);add("Only "+pad(signal[1]),[signal[1]]);add("Remove both",signal);
  }else if(signal.length===1){
    add("Remove "+pad(signal[0]),signal);
  }else{
    const worst=[...cache.values()].sort((a,b)=>a.gap-b.gap)[0];
    add("Try closest margin",worst.d);
  }

  $("keptOnly").checked=false;
  change(signal);
}
function change(next){
  mask=[...new Set(next.filter(i=>Number.isInteger(i)&&i>=0&&i<num))].sort((a,b)=>a-b).slice(0,2);
  hot=null;
  $("a").value=String(mask[0]??-1);$("b").value=String(mask[1]??-1);
  for(const btn of $("preset").children)pin(btn,Number(btn.dataset.target)===pos(mask));
  pin($("full"),!compressed);pin($("archive"),compressed);
  const z=score(ballots,mask,compressed),base=score(ballots,[],compressed);
  const idx=win(z);
  const order=names.map((_,i)=>i).sort((a,b)=>z[b]-z[a]||a-b);
  const gap=z[idx]-z[order[1]];
  $("status").textContent=(compressed?"Archive":"Full stream")+" · "+(compressed?mask.filter(x=>current.keep.includes(x)).length:mask.length)+" removed";
  $("diagnosis").innerHTML=idx===lead?names[lead]:names[lead]+'<span>→</span><strong class="signal" style="font-weight:500">'+names[idx]+'</strong>';
  $("gap").textContent=gap?names[idx]+" leads "+names[order[1]]+" by "+fmt(gap)+" points":"Tied with "+names[order[1]]+". First in service order wins.";
  $("reset").disabled=!mask.length;
  $("scores").innerHTML='<div class="labels"><span>Service</span><span></span><span>Score</span><span>Change</span></div>'+
    order.map(i=>{
      let scale=Math.max(1,...base);
      return '<div class="score '+(i===idx?"best ":"")+(idx!==lead?"changed":"")+'"><strong>'+names[i]+'</strong><div class="track"><i style="width:'+(100*z[i]/scale)+'%"></i>'+
        (base[i]>0?'<b style="left:'+(100*base[i]/scale)+'%"></b>':'')+'</div><span>'+fmt(z[i])+'</span><span>'+signed(z[i]-base[i])+'</span></div>';
    }).join("");
  const ok=names[idx]===current.truth;
  $("truth").innerHTML='<strong>'+current.truth+'</strong> · '+labels[current.mode]+' · '+(ok?'correct diagnosis':'<span class="signal">incorrect diagnosis</span>')+
   (compressed&&mask.some(i=>!current.keep.includes(i))?'<p class="sub">The archive already omitted a selected trace.</p>':'');
  $("focusRows").innerHTML=mask.length ? mask.map(i=>{
    const row=current.records[i],lost=full[lead]-cache.get(code(i,i)).z[lead];
    return '<div><span>Trace '+pad(i)+'</span><code>'+row[0].slice(0,8)+'…</code><span>'+row[1]+'</span><span>'+fmt(lost)+' lost</span></div>';
  }).join("")+'<p>Individual losses for '+names[lead]+' on the full stream</p>':
    '<p>All traces restored. Choose a cell or use the trace selectors.</p>';
  if(view==="ledger")ledger();
  draw();
}
const map=$("matrix"),ctx=map.getContext("2d"),origin=32,pitch=10;
function draw(){
  const selected=pos(mask);
  ctx.setTransform(2,0,0,2,0,0);
  ctx.clearRect(0,0,528,528);
  const extent=Math.max(1,margin(full));
  for(let a=0;a<num;a++)for(let b=0;b<=a;b++){
    const item=cache.get(code(a,b));
    const x=origin+b*pitch,y=origin+a*pitch;
    const value=Math.max(0,Math.min(1,item.gap/extent));
    let shade=Math.round(170-101*value);
    if(a===b)shade+=18;
    ctx.fillStyle=item.changed?"#ff7186":"rgb("+shade+","+(shade+1)+","+(shade+8)+")";
    if(item.changed){
      ctx.beginPath();ctx.moveTo(x+4,y-1);ctx.lineTo(x+9,y+4);ctx.lineTo(x+4,y+9);ctx.lineTo(x-1,y+4);ctx.fill();
    }else ctx.fillRect(x,y,8,8);
  }
  const chosen=hot??selected;
  const a=Math.floor(chosen/1000),b=chosen%1000;
  ctx.font=(map.offsetWidth>400?"13px":"17px")+' "Public Sans",sans-serif';
  ctx.textBaseline="middle";
  for(let axis=0;axis<2;axis++){
    let focus=axis?a:b;
    for(let i=0;i<num;i++){
      if(i!==focus && (i!==0 && (i+1)%8 || (focus>=0 && Math.abs(i-focus)<3)))continue;
      ctx.fillStyle=i===focus?"#b4d6ff":"#bcbec6";ctx.textAlign=axis?"right":"center";
      const pos=origin+i*pitch+4;
      ctx.fillText(pad(i),axis?22:pos,axis?pos:16);
    }
  }
  if(chosen>=0){
    const x=origin+b*pitch+4,y=origin+a*pitch+4;
    ctx.lineWidth=1.5;ctx.strokeStyle="#76b4ff";ctx.beginPath();
    ctx.moveTo(x,24);ctx.lineTo(x,y-8);ctx.moveTo(25,y);ctx.lineTo(x-8,y);ctx.stroke();
    ctx.strokeStyle="white";ctx.lineWidth=2;ctx.strokeRect(x-7,y-7,14,14);
    const item=cache.get(chosen);
    $("hover").textContent=(hot!==null?"Preview  ":"Removed  ")+item.d.map(pad).join(" + ")+"   /   "+names[lead]+" margin "+signed(item.gap);
  }else $("hover").textContent="Diagonal cells remove one trace";
}
function locate(e){
  const r=map.getBoundingClientRect();
  const a=Math.floor(((e.clientY-r.top)*528/r.height-origin)/pitch);
  const b=Math.floor(((e.clientX-r.left)*528/r.width-origin)/pitch);
  return a>=0&&b>=0&&b<=a&&a<num?code(a,b):null;
}
map.onpointermove=e=>{if(e.pointerType!=="touch"){hot=locate(e);draw()}};
map.onpointerleave=()=>{hot=null;draw()};
map.onclick=e=>{const id=locate(e);if(id!==null)change(cache.get(id).d)};
$("a").onchange=()=>change([+$("a").value,+$("b").value]);
$("b").onchange=()=>change([+$("a").value,+$("b").value]);
$("reset").onclick=()=>change([]);
$("full").onclick=()=>{compressed=false;change(mask)};
$("archive").onclick=()=>{compressed=true;change(mask)};
$("choose").onchange=()=>load(+$("choose").value);
$("pairCase").onclick=()=>load(c0);
$("badCase").hidden=bad<0;
$("badCase").onclick=()=>load(bad);
$("safeCase").onclick=()=>load(safe);

function ledger(){
  $("ledgerInfo").textContent=mask.length?"Removed "+mask.map(pad).join(" + ")+". Restore a trace to change your selection.":"Choose up to two traces";
  $("rows").innerHTML=current.records.map((r,i)=>{
    const stored=current.keep.includes(i),sel=mask.includes(i);
    if($("keptOnly").checked&&!stored)return "";
    return '<tr class="'+(sel?"selected":"")+'"><td>'+pad(i)+'</td><td><code title="'+r[0]+'">'+r[0].slice(0,10)+'…</code></td><td>'+r[1]+'</td><td>'+fmt(Math.round(r[2]/1000))+' µs</td><td>'+r[4]+'</td><td>'+fmt(r[3])+'</td><td>'+fmt(ballots[i][lead])+'</td><td>'+(stored?'Yes':'No')+'</td><td><button data-trace="'+i+'" '+(!sel&&mask.length===2?'disabled':'')+'>'+(sel?'Restore':'Remove')+'</button></td></tr>';
  }).join("");
}
$("rows").onclick=e=>{
  const item=e.target.closest("button");if(!item)return;
  const i=+item.dataset.trace;
  change(mask.includes(i)?mask.filter(j=>i!==j):[...mask,i]);
  $("rows").querySelector('[data-trace="'+i+'"]').focus({preventScroll:true});
};
$("keptOnly").onchange=ledger;
function panel(id){
  view=id;
  $("caseTitle").hidden=$("incidentPick").hidden=id==="compare";
  if(id==="compare")compareBench();
  for(const b of document.querySelectorAll("[data-panel]")){
    pin(b,b.dataset.panel===id);
    $(b.dataset.panel).hidden=b.dataset.panel!==id;
  }
  if(id==="ledger")ledger();
  if(id==="replay")draw();
  window.scrollTo(0,0);
}
for(const b of document.querySelectorAll("[data-panel]"))b.onclick=()=>panel(b.dataset.panel);
$("back").onclick=()=>panel("replay");
$("check").onclick=async()=>{
  const target=current;
  $("result").textContent="Recomputing scores…";
  try{
    const flat=[];
    const replay=d=>flat.push(...score(target.records.map(encode),d));
    replay([]);
    for(let i=0;i<num;i++)replay([i]);
    for(let i=0;i<num;i++)for(let j=i+1;j<num;j++)replay([i,j]);
    const view=new DataView(new ArrayBuffer(flat.length*4));
    flat.forEach((v,i)=>view.setInt32(i*4,v,true));
    const hash=await crypto.subtle.digest("SHA-256",view.buffer);
    const hex=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
    if(target!==current)return;
    $("result").textContent=hex===target.check?fmt(flat.length)+" scores match across "+fmt(flat.length/names.length)+" states":"Mismatch. Verify the published file with checker.py.";
  }catch(error){$("result").textContent="Digest unavailable here. Open over HTTPS or check the files locally with checker.py."}
};
let budget="20";
function compareBench(){
  const group=comparisons[$("traffic").value];
  const a=group.methods;
  const keys=[["full","Full telemetry"],["projection","Exact archive"],["all_scores","All scores"],["collector","Collector rule"],["head20","Head at 20%"],["uniform_"+budget,"Uniform"],["tail_"+budget,"Error first"],["unisage_"+budget,"UniSage adapter"],["mw_"+budget,"Manyworlds"]];
  const pct=x=>(100*x).toFixed(2)+"%";
  $("benchLead").textContent=fmt(group.n)+" incidents · "+fmt(group.bytes)+" OTLP bytes · "+pct(a.projection.bytes/group.bytes)+" kept by the exact archive";
  for(const button of document.querySelectorAll("[data-cap]"))pin(button,button.dataset.cap===budget);
  $("benchRows").innerHTML=keys.map(([key,label],i)=>{
    const r=a[key];
    return '<tr class="'+(key==="projection"||i===8?"featured":"")+'"><td>'+label+'</td><td>'+fmt(r.correct)+'<span class="rate">'+pct(r.correct/group.n)+'</span></td><td title="'+fmt(r.bytes)+' bytes">'+pct(r.bytes/group.bytes)+'</td><td>'+fmt(r.stable_correct)+'</td><td>'+fmt(r.stable_wrong)+'</td><td>'+fmt(r.changed_worlds)+'</td><td>'+r.cost.toFixed(3)+'</td></tr>';
  }).join("");
  $("budgetNote").textContent=(budget==="equal"?"Matched uses the exact archive’s byte count as each incident’s ceiling.":"Each incident has a strict "+budget+"% byte ceiling.")+" The ceiling applies to the last four rows. Whole traces may leave unused space.";
}
$("traffic").onchange=compareBench;
for(const button of document.querySelectorAll("[data-cap]"))button.onclick=()=>{budget=button.dataset.cap;compareBench()};
try{
  checked(c0>=0 && safe>=0,"Missing examples");
  function fromLink(){
    const key=location.hash.slice(1);
    const selected=cases.findIndex(c=>c.key===key);
    load(selected<0?c0:selected);
    panel(key==="results"?"compare":key==="proof"?"proof":"replay");
  }
  fromLink();
  window.addEventListener("hashchange",fromLink);
  document.fonts.ready.then(draw);
  window.addEventListener("resize",draw);
}catch(error){$("finding").textContent="Unable to validate the captured records. "+error.message;throw error}
