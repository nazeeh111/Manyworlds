"use strict";
// Shared by the browser and the offline JavaScript conformance test.
const Worlds=(()=>{
  const check=(p,m)=>{if(!p)throw Error(m)};
  const N=48,C=6;
  const win=z=>Math.max(...z)>0?z.indexOf(Math.max(...z)):C;
  const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  function encode(votes,r){
    const codes=r.slice(3),v=codes.map(k=>votes[k]),a=Math.max(...v);
    check(v.length===C&&Number.isInteger(a)&&a<=63,"Invalid trace row");
    if(!a||v.indexOf(a)!==v.lastIndexOf(a))return null;
    const c=v.indexOf(a),cell=(codes[c]-1)%24;
    return [c,cell>=8?2:cell>=4?1:0,a];
  }
  function engine(profile,window){
    check(window.rows.length===N&&profile.rank===5,"Wrong model profile");
    const rows=window.rows.map(o=>encode(profile.votes,o));
    const pools=Array.from({length:18},()=>[]);
    rows.forEach((r,i)=>{if(r)pools[3*r[0]+r[1]].push([i,r[2]])});
    for(const q of pools)q.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);
    function scores(gone=[]){
      const z=Array(C).fill(0);
      for(let h=0;h<18;h++){
        let left=5,sum=0;
        for(const [i,v] of pools[h])if(!gone.includes(i)){
          sum+=v;if(--left===0)break;
        }
        const s=Math.floor(h/3);
        if(sum>z[s])z[s]=sum;
      }
      return z;
    }
    const base=scores(),who=win(base);
    check(eq(base,window.scores),"Original scores disagree");
    return {rows,pools,scores,base,who};
  }
  // Every digit fits in 49 bits. Use arbitrary-precision arithmetic until
  // decoding. No output count is larger than 2^48.
  function census(pools){
    const x=1n<<49n,free=[1n];
    for(let i=1;i<=N;i++)free.push(free[i-1]*(x+1n));
    const add=(a,k,v)=>a.set(k,(a.get(k)||0n)+v);
    const merge=(a,b)=>{
      const keys=Array.from(new Set([...a.keys(),...b.keys()])).sort((p,q)=>p-q);
      let p=0n,q=0n,old=0n;
      const out=new Map();
      for(const key of keys){
        p+=a.get(key)||0n;q+=b.get(key)||0n;
        const mass=p*q;
        if(mass!==old)out.set(key,mass-old);
        old=mass;
      }
      return out;
    };
    let zero=N;
    let board=new Map([[0,1n]]);
    for(let j=0;j<pools.length;j++){
      const seq=pools[j];
      if(!seq.length)continue;
      const s=Math.floor(j/3);
      zero-=seq.length;
      // Total order: higher score, then earlier service. All channels
      // of one service share a score key.
      let live=new Map([[0,1n]]);
      const closed=new Map();
      for(let i=0;i<seq.length;i++){
        const next=new Map(),v=seq[i][1];
        for(const [key,mass] of live){
          add(next,key,mass*x);
          if(key>=4*512)add(closed,(key%512+v)*8+C-s,mass*free[seq.length-i-1]);
          else add(next,key+512+v,mass);
        }
        live=next;
      }
      for(const [key,mass] of live)add(closed,key?(key%512)*8+C-s:0,mass);
      board=merge(board,closed);
    }
    const totals=Array(C+1).fill(0n);
    for(const [key,v] of board)totals[key?C-key%8:C]+=v*free[zero];
    const counts=totals.map(v=>Array.from({length:N+1},(_,k)=>Number((v>>BigInt(49*k))&(x-1n))));
    for(let k=0;k<=N;k++)check(counts.reduce((s,z)=>s+z[k],0)===choose(N,k),"Incomplete count");
    return counts;
  }
  const binom=[[1]];
  for(let n=1;n<=N;n++)binom.push(Array.from({length:n+1},(_,k)=>(binom[n-1][k-1]||0)+(binom[n-1][k]||0)));
  const choose=(n,k)=>binom[n][k];
  function probabilities(counts,p){
    return counts.map(row=>row.reduce((s,v,i)=>s+v*Math.pow(p,i)*Math.pow(1-p,row.length-1-i),0));
  }
  function verifyTargets(e,q,hist){
    for(let t=0;t<=C;t++){
      const pos=q.targets[t],d=hist[t].findIndex(v=>v>0);
      check(d<0?pos===null:pos&&pos.length===d&&new Set(pos).size===d&&win(e.scores(pos))===t,"Target path disagreement");
    }
    check(q.one===N-hist[e.who][1]&&q.two===choose(N,2)-hist[e.who][2],"Reversal mismatch");
  }
  function losses(q,causes){
    return q.rows.flatMap((r,i)=>causes.includes(r[2])||causes.includes(6+Math.floor(i/4))?[i]:[]);
  }
  function hex(bytes){return Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join("")}
  async function sha(payload){
    return new Uint8Array(await crypto.subtle.digest("SHA-256",payload));
  }
  async function checksum(counts){
    return hex(await sha(new TextEncoder().encode(JSON.stringify(counts))));
  }
  function fromHex(text){return Uint8Array.from(text.match(/../g),k=>parseInt(k,16))}
  async function frame(profile,q,e){
    const payload=[77,87,51,67,1,...fromHex(profile.fingerprint),...fromHex(q.hash),0,0,0,N];
    q.rows.forEach((r,i)=>{
      const vote=e.rows[i];
      payload.push(vote?1:0,...fromHex(r[0]));
      if(vote)payload.push(vote[0],64*vote[1]+vote[2]);
    });
    const data=Uint8Array.from([...payload,...await sha(Uint8Array.from(payload))]);
    check(data.length===q.indexBytes&&hex(await sha(data))===q.index,"Index digest does not match the capture");
    return data;
  }
  return {N,C,win,eq,engine,census,verifyTargets,choose,probabilities,losses,checksum,frame};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=Worlds;
