// Exercise only the pure scoring layer. No DOM or browser dependency.
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const {voteVector,pool}=require('../web/scoring.js');
const html=fs.readFileSync(process.argv[2]||'docs/index.html','utf8');
const obj=JSON.parse(html.split('<script id="capture" type="application/json">')[1].split('</script>')[0]);
const {model,cases}=obj;
assert.equal(cases.length,384);
const summary=JSON.parse(fs.readFileSync("results/summary.json","utf8"));
for (const [key,group] of Object.entries(obj.comparisons)) {
  const report=key==="all"?summary:summary.by_traffic[key];
  assert.equal(group.n,report.n);
  assert.equal(group.bytes,report.bytes);
  for (const [policy,entry] of Object.entries(group.methods)) {
    for (const [k,v] of Object.entries(entry)) {
      const want=report.policies[policy];
      assert.equal(v,k==="cost"?want.verification.us.groups_bound.p50:want[k]);
    }
  }
}
assert.deepEqual(model,JSON.parse(fs.readFileSync("weights/joint.json","utf8")));
let total=0,count=0,retained=0;
for(const data of cases) {
  const ballots=data.records.map(r=>voteVector(model,r));
  const n=ballots.length;
  const scores=[];
  const append=mask=>{
    let a=pool(model,ballots,mask);
    let b=pool(model,ballots,mask,data.keep);
    assert.equal(a.indexOf(Math.max(...a)),b.indexOf(Math.max(...b)),data.key);
    scores.push(...a);
    total++;
  };
  append([]);
  for(let i=0;i<n;i++)append([i]);
  for(let i=0;i<n;i++)for(let j=i+1;j<n;j++)append([i,j]);
  const result=Buffer.alloc(scores.length*4);
  scores.forEach((v,i)=>result.writeInt32LE(v,i*4));
  assert.equal(createHash('sha256').update(result).digest('hex'),data.check,data.key);
  data.records.forEach((r,i)=>{count+=r[3];if(data.keep.includes(i))retained+=r[3]});
}
assert.equal(total,451968);
assert.equal(count,39918537);
assert.equal(retained,8005263);
console.log({verifiedMatrices:cases.length,verifiedWorlds:total,fullBytes:count,archiveBytes:retained});
