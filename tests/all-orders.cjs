"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs"),zlib=require("node:zlib");
const W=require("../lab/engine.js");
const html=fs.readFileSync(process.argv[2]||"docs/v3.html","utf8");
const data=JSON.parse(html.split('<script type="application/json" id="evidence">')[1].split('</script>')[0]);
if(!globalThis.crypto)globalThis.crypto=require("node:crypto").webcrypto;
const archive=(folder,name)=>zlib.gunzipSync(fs.readFileSync(folder+"/"+name+".jsonl.gz"))
  .toString().trimEnd().split("\n").map(r=>JSON.parse(r));
(async()=>{
  let profiles=0,cases=0,coefficients=0,targets=0,assignments=0;
  for(const id of ["first","paired"]){
    const first=id==="first",p=data[id],folder=first?"v3/results":"v3/paired/results";
    const records=archive(folder,first?"extended":"diagnosis");
    const groups=first?null:archive(folder,"outages");
    if(!first){
      for(const k of ["sparse","compressed"])assert.deepEqual(p.report[k],JSON.parse(fs.readFileSync(folder+"/"+k+".json")));
      assert.deepEqual(p.report.costs,JSON.parse(fs.readFileSync("v3/economy/results/summary.json")).all);
    }
    const withdrawn=first?archive(folder,"interventions"):null;
    assert.equal(p.cases.length,first?768:960);
    assert.equal(records.length,p.cases.length);
    for(const [i,q] of p.cases.entries()){
      const record=records[i];
      const claim=first?record.arms.incident:record.result;
      assert.equal(record.id,"test-"+q.id);
      const e=W.engine(p,q);
      const hist=W.census(e.pools);
      assert.deepEqual(hist,claim.counts);
      assert.equal(q.checksum,await W.checksum(hist));
      assert.equal(q.index,claim.index_hash);
      const frame=await W.frame(p,q,e);
      assert.equal(frame.length,claim.index_bytes);
      W.verifyTargets(e,q,hist);
      targets+=q.targets.filter(t=>t).length;
      if(first){
        assert.deepEqual(q.arm.deleted,e.scores(q.affected));
        assert.deepEqual(q.arm.deleted,withdrawn[i].removed_scores);
        assert.deepEqual(q.arm.repeat,record.arms.repeat.scores);
        assert.deepEqual(q.arm.repair,record.arms.repair.scores);
      }else{
        const g=groups[i];
        assert(q.risk);
        for(const key of ["lower","upper"]){
          const {curve,rate,example,changed,exampleMass,atNine}=q.risk[key];
          assert.equal(curve.length,49);
          assert.equal(new Set(example).size,9);
          const expected=curve.reduce((s,v,k)=>s+W.choose(48,k)*v*.19**k*.81**(48-k),0);
          assert(Math.abs(rate-expected)<2e-12);
          const p=W.probabilities(hist,.19)[e.who];
          assert(q.risk.lower.rate<=(1-p)+1e-12&&q.risk.upper.rate>=(1-p)-1e-12);
          const [flips,total]=atNine.map(BigInt);
          assert.equal(curve[9]===0,flips===0n);
          assert.equal(curve[9]===1,flips===total);
          assert.equal(W.win(e.scores(example))!==e.who,changed);
          assert(BigInt(exampleMass)>0n&&BigInt(exampleMass)<=(changed?flips:total-flips));
          assert(curve[9]===0?W.win(e.scores(example))===e.who:curve[9]===1?W.win(e.scores(example))!==e.who:true);
        }
        for(const key of ["counts","route","batch","paths","nodes"])assert.deepEqual(q.causes[key],g[key]);
        for(const [j,t] of q.causes.paths.entries())if(t){
          // JSON object order is irrelevant. The wire convention puts routes first.
          const ids=t.map(k=>k.startsWith("route/")?data.routes.indexOf(k.slice(6)):6+Number(k.slice(6)));
          assert.equal(W.win(e.scores(W.losses(q,ids))),j);
        }
        for(const [key,table] of [["independent",hist],["both",g.counts],["route",g.route],["batch",g.batch]]){
          const r=W.probabilities(table,key==="both"?.10:.19);
          for(let j=0;j<r.length;j++){
            const [a,b=1]=g.probabilities[key][j].split("/");
            assert(Math.abs(r[j]-Number(a)/Number(b))<1e-12);
          }
        }
        assignments+=2**18;
      }
      cases++;
      coefficients+=7*49;
    }
    console.log(id,p.cases.length,"windows verified");
    profiles++;
  }
  console.log({profiles,cases,coefficients,targets,assignments});
})().catch(e=>{console.error(e);process.exitCode=1});
