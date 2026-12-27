"use strict";
const Evidence=(()=>{
  const insist=(ok,message)=>{if(!ok)throw new Error(message)};
  const winner=z=>z.indexOf(Math.max(...z));
  const equal=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
  const eachMask=(n,visit)=>{
    visit([]);
    for(let i=0;i<n;i++)visit([i]);
    for(let i=0;i<n;i++)for(let j=i+1;j<n;j++)visit([i,j]);
  };
  function encode(model,row){
    const error=row[5],logs=row[6];
    const latency=row[7].map((t,i)=>t<0?-1:model.cuts_ns[model.services[i]].filter(x=>t>=x).length);
    return latency.map((a,i)=>{
      if(a<0)return [0,0];
      let peer=0,other=0;
      latency.forEach((v,j)=>{
        if(i===j||v<0)return;
        peer=Math.max(peer,v);
        if(((error>>j)&1)||logs[j]>=13)other=1;
      });
      const failed=(error>>i)&1,level=logs[i]>=17?2:logs[i]>=13?1:0;
      const id=1+192*a+24*Math.floor(peer/3)+12*failed+4*level+2*other+((error>>latency.length)&1);
      return [failed?2:level,model.votes[id]];
    });
  }
  function plan(model,records){
    const pools=model.services.map(()=>[[],[],[]]);
    const votes=records.map((row,i)=>{
      const encoded=encode(model,row);
      encoded.forEach(([h,v],s)=>{if(v)pools[s][h].push([i,v])});
      return encoded;
    });
    pools.forEach(channels=>channels.forEach(p=>p.sort((a,b)=>b[1]-a[1]||a[0]-b[0])));
    function scores(d=[],keep=null){
      const result=[];
      for(const channels of pools){
        let best=0;
        for(const p of channels){
          let t=0,n=0;
          for(const [i,v] of p){
            if(d.includes(i)||(keep&&!keep.has(i)))continue;
            t+=v;
            if(++n===model.rank)break;
          }
          best=Math.max(best,t);
        }
        result.push(best);
      }
      return result;
    }
    return {votes,pools,scores};
  }
  function fresh(model,records,removed){
    const seen=model.services.map(()=>[[],[],[]]);
    for(let i=0;i<records.length;i++){
      if(removed.includes(i))continue;
      encode(model,records[i]).forEach(([h,v],c)=>seen[c][h].push(v));
    }
    return seen.map(channels=>Math.max(...channels.map(a=>a.sort((x,y)=>y-x)
      .slice(0,model.rank).reduce((a,b)=>a+b,0))));
  }
  function matrix(n,scores,keep){
    const values=new Int32Array((1+n*(n+1)/2)*scores([]).length);
    let index=0,one=0,pairs=0;
    const original=winner(scores([]));
    eachMask(n,mask=>{
      const full=scores(mask);
      const w=winner(full);
      if(w!==original){
        if(mask.length===1)one++;
        else pairs++;
      }
      const reduced=scores(mask,keep);
      insist(w===winner(reduced)&&(!full[w]||reduced[w]>0),"Archive changed a decision");
      values.set(full,index);index+=full.length;
    });
    return {values,one,pairs};
  }
  // A 12-digit hex word records which of 48 original trace positions survived.
  // Use BigInt because bitwise operators on JS numbers truncate to 32 bits.
  function inspect(data,scores,tape,i){
    const word=tape.slice(12*i,12*i+12);
    insist(/^[0-9a-f]{12}$/.test(word)&&data.records.length===48,"Bad policy mask");
    const bits=BigInt("0x"+word),keep=new Set();
    let bytes=0;
    data.records.forEach((r,j)=>{
      if(bits&(1n<<BigInt(j))){keep.add(j);bytes+=r[3]}
    });
    const base=scores([],keep),label=winner(base),changes=[0,0,0];
    let depth=3,first=null;
    eachMask(48,d=>{
      const a=winner(scores(d)),b=winner(scores(d,keep));
      if(a!==b){
        changes[d.length]++;
        if(!first)first={d,a,b};
      }
      if(b!==label)depth=Math.min(depth,d.length);
    });
    return {keep,bytes,base,label,depth,first,changes};
  }
  function receipt(data,scores){
    const {records,receipt:q}=data;
    const n=records.length,bits=Array.from({length:n},(_,i)=>1n<<BigInt(i));
    const positions=m=>bits.flatMap((b,i)=>m&b?[i]:[]);
    const cost=q.kept.reduce((s,i)=>s+records[i][3],0);
    insist(q.minimum_bytes&&q.bytes===cost,"Archive price");
    const edges=q.obstructions.map(([d,e])=>{
      const omit=BigInt(e);
      const gone=positions(BigInt(d));
      const skip=positions(omit);
      insist(gone.length<=q.budget&&skip.some(i=>q.kept.includes(i))&&!(BigInt(d)&omit),"Invalid obstruction");
      const a=scores(gone),b=scores([...gone,...skip]),w=winner(a);
      insist(winner(b)!==w||(a[w]>0&&b[w]===0),"Not a failing completion");
      return omit;
    }).sort((a,b)=>positions(a).length-positions(b).length);
    const memo=new Map();
    function min(todo){
      if(!todo.length)return 0;
      const key=todo.join(",");
      if(!memo.has(key)){
        const best=Math.min(...positions(todo[0]).map(i=>
          records[i][3]+min(todo.filter(e=>!(e&bits[i])))));
        memo.set(key,best);
      }
      return memo.get(key);
    }
    insist(min(edges)===cost,"Insufficient lower bound");
    return edges.length;
  }
  return {encode,plan,matrix,fresh,inspect,receipt,eachMask,winner,equal,insist};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=Evidence;
