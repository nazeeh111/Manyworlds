"use strict";
function voteVector(model,row){
  const flags=row[5],logs=row[6];
  const levels=row[7].map((ns,i)=>ns<0?-1:model.cuts_ns[model.services[i]].filter(c=>ns>=c).length);
  return levels.map((level,i)=>{
    if(level<0)return 0;
    let peer=0,alarm=0;
    levels.forEach((v,j)=>{
      if(i!==j && v>=0){
        peer=Math.max(peer,v);
        if((flags>>j)&1 || logs[j]>=13)alarm=1;
      }
    });
    const bin=logs[i]>=17?2:logs[i]>=13?1:0;
    const id=1+192*level+24*Math.floor(peer/3)+12*((flags>>i)&1)+4*bin+2*alarm+((flags>>model.services.length)&1);
    return model.votes[id];
  });
}
function pool(model,rows,d,selected=null){
  const keep=rows.filter((v,i)=>!d.includes(i) && (!selected||selected.includes(i)));
  return model.services.map((_,j)=>keep.map(v=>v[j]).sort((a,b)=>b-a).slice(0,model.rank).reduce((s,x)=>s+x,0));
}

if(typeof module!=="undefined" && module.exports)module.exports={voteVector,pool};
