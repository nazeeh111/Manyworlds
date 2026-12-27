"use strict";
const fs=require("node:fs"),zlib=require("node:zlib"),assert=require("node:assert/strict");
const {createHash}=require("node:crypto");
const Lab=require("../web/engine.js");
const arg=process.argv[2]||"docs/index.html";
const cached=arg.endsWith(".gz");
const obj=cached?JSON.parse(zlib.gunzipSync(fs.readFileSync(arg))).data:
  JSON.parse(fs.readFileSync(arg,"utf8").split('<script id="capture" type="application/json">')[1].split("</script>")[0]);
assert.equal(obj.cases.length,768);
assert.deepEqual(obj.model,JSON.parse(fs.readFileSync("v2/weights/joint.json")));
const keys=new Set();
let worlds=0,receipts=0,total=0,bytes=0;
for(const q of obj.cases){
  const {scores}=Lab.plan(obj.model,q.records);
  keys.add(q.key);
  const keep=new Set(q.receipt.kept);
  const m=Lab.matrix(q.records.length,scores,keep);
  const bytes32=Buffer.alloc(m.values.length*4);
  m.values.forEach((x,i)=>bytes32.writeInt32LE(x,i*4));
  assert.equal(createHash("sha256").update(bytes32).digest("hex"),q.check,q.key);
  assert.deepEqual(scores([]),q.proof.scores);
  assert.equal(m.one,q.single);assert.equal(m.pairs,q.pairs);
  const cut=q.proof.deleted.map(id=>q.records.findIndex(r=>r[0]===id));
  assert.equal(cut.length,m.one?1:m.pairs?2:0);
  if(cut.length)assert.deepEqual(scores(cut),q.proof.after_scores);
  if(q.key===obj.example)Lab.eachMask(q.records.length,d=>assert.deepEqual(Lab.fresh(obj.model,q.records,d),scores(d)));
  const restored=new Set([...keep,...q.records.map((_,i)=>i).filter(i=>i%3===1)]);
  for(const d of [[],cut,[1,16],[6],[0,47]])assert.equal(Lab.winner(scores(d)),Lab.winner(scores(d,restored)));
  receipts+=Lab.receipt(q,scores);
  worlds+=m.values.length/6;
  total+=q.records.reduce((s,r)=>s+r[3],0);
  bytes+=q.receipt.bytes;
}
assert.equal(keys.size,768);
const check=JSON.parse(fs.readFileSync("v2/results/challenge.json"));
assert.equal(worlds,check.worlds);
assert.equal(bytes,check.archive_bytes);
assert.equal(receipts,check.obstructions);
if(!cached){
  assert.equal(obj.results.all.bytes,total);
  assert.deepEqual(obj.stats,check);
  const trials=zlib.gunzipSync(fs.readFileSync("v2/results/trials.jsonl.gz")).toString().trim().split("\n").map(line=>JSON.parse(line));
  const plans=obj.cases.map(q=>Lab.plan(obj.model,q.records));
  assert.deepEqual(Object.keys(obj.selections).sort(),Object.keys(obj.results.all.methods).sort());
  assert.deepEqual(Object.keys(obj.outcomes).sort(),Object.keys(obj.selections).sort());
  for(const [method,tape] of Object.entries(obj.outcomes)){
    assert.equal(tape.length,768);
    assert.equal(obj.selections[method].length,12*768);
    trials.forEach((r,i)=>{
      assert.equal(r.id,obj.cases[i].key);
      const q=r.methods[method];
      assert.equal(+tape[i],(q.correct?0:2)+(q.depth===3?1:0));
      const z=Lab.inspect(obj.cases[i],plans[i].scores,obj.selections[method],i);
      assert.deepEqual([...z.keep],q.keep);
      assert.deepEqual(z.base,q.scores);
      assert.equal(obj.model.services[z.label],q.label);
      assert.equal(z.bytes,q.bytes);
      assert.equal(z.depth,q.depth);
      assert.deepEqual(z.changes,q.disagreements);
      assert.equal(z.first!==null,q.disagreements.some(Boolean));
    });
  }
  console.log("Retention policies checked:",Object.keys(obj.selections).length*768*1177,"states");
  const stats=JSON.parse(fs.readFileSync("v2/results/summary.json"));
  for(const [key,part] of Object.entries(obj.results)){
    const block=key==="all"?stats:stats.by_stratum[key];
    assert.equal(part.n,block.n);
    for(const [policy,summary] of Object.entries(part.methods)){
      const entry=block.methods[policy];
      for(const [k,v] of Object.entries(summary)){
        const value=k==="cost"?entry.us.bounded_branch.p50:k==="select"?entry.us.select.p50:entry[k];
        assert.equal(v,value);
      }
    }
  }
}
console.log({cases:keys.size,worlds,receipts,total,bytes});
