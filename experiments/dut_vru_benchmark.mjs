import {mkdir,writeFile} from 'node:fs/promises';
function evaluate(inputs){
 const fps=23.98, history=24, horizons=[24,48,72], stride=72;
 const methods=["stationary","cv_endpoint","linear_fit","quadratic_fit"];
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 function fit(xs,ys,degree){
  const n=degree+1, M=Array.from({length:n},(_,i)=>Array.from({length:n+1},(_,j)=>j<n?xs.reduce((s,t)=>s+t**(i+j),0):xs.reduce((s,t,k)=>s+t**i*ys[k],0)));
  for(let i=0;i<n;i++){let p=i;for(let j=i+1;j<n;j++)if(Math.abs(M[j][i])>Math.abs(M[p][i]))p=j;[M[i],M[p]]=[M[p],M[i]];const q=M[i][i];if(Math.abs(q)<1e-12)throw Error("Singular fit");M[i]=M[i].map(v=>v/q);for(let j=0;j<n;j++)if(j!==i){const f=M[j][i];M[j]=M[j].map((v,k)=>v-f*M[i][k])}}
  return M.map(row=>row[n]);
 }
 const all=[],files=[];
 for(const [clip,o] of Object.entries(inputs)){
  const lines=o.content.trim().split(/\r?\n/), keys=lines.shift().split(","), tracks=new Map();
  for(const l of lines){const a=Object.fromEntries(l.split(",").map((v,i)=>[keys[i],v]));const p=[+a.x_est,+a.y_est];if(![+a.frame,...p].every(Number.isFinite))throw Error("Nonfinite observation");if(!tracks.has(a.id))tracks.set(a.id,new Map());const t=tracks.get(a.id);if(t.has(+a.frame))throw Error("duplicate frame");t.set(+a.frame,p)}
  files.push({clip,blob_sha:o.sha,rows:lines.length,agents:tracks.size});
  for(const [id,t] of tracks){
   const frames=[...t.keys()].sort((a,b)=>a-b);let last=-Infinity;
   for(const f of frames){
    if(f-last<stride)continue;
    const past=Array.from({length:history+1},(_,i)=>t.get(f-history+i));if(past.some(p=>!p))continue;
    const future=Array.from({length:Math.max(...horizons)},(_,i)=>t.get(f+i+1));if(future.some(p=>!p))continue;
    last=f;
    const ts=past.map((_,i)=>(i-history)/fps), end=past.at(-1),first=past[0];
    const coefficients={linear_fit:[0,1].map(k=>fit(ts,past.map(p=>p[k]-end[k]),1)),quadratic_fit:[0,1].map(k=>fit(ts,past.map(p=>p[k]-end[k]),2))};
    const predict=(m,k,u)=>m==="stationary"?end[k]:m==="cv_endpoint"?end[k]+(end[k]-first[k])*u/(history/fps):end[k]+coefficients[m][k].slice(1).reduce((s,c,i)=>s+c*u**(i+1),0);
    for(const m of methods){const e=future.map((p,i)=>Math.hypot(p[0]-predict(m,0,(i+1)/fps),p[1]-predict(m,1,(i+1)/fps)));for(const h of horizons)all.push({clip,id,m,h,ade:mean(e.slice(0,h)),fde:e[h-1]})}
   }
  }
 }
 if(!all.length)throw Error("No complete windows");
 const summarize=rows=>methods.flatMap(m=>horizons.map(h=>{
  const r=rows.filter(x=>x.m===m&&x.h===h);if(!r.length)return {method:m,horizon_s:h/fps,windows:0,track_macro_ade_m:null,track_macro_fde_m:null};
  const track=new Map();for(const x of r){const k=x.clip+":"+x.id;if(!track.has(k))track.set(k,[]);track.get(k).push(x)}
  return {method:m,horizon_s:h/fps,windows:r.length,tracks:track.size,window_mean_ade_m:mean(r.map(x=>x.ade)),window_mean_fde_m:mean(r.map(x=>x.fde)),track_macro_ade_m:mean([...track.values()].map(a=>mean(a.map(x=>x.ade)))),track_macro_fde_m:mean([...track.values()].map(a=>mean(a.map(x=>x.fde))))}
 }));
 return {source_commit:"80b8c746833664cd1e5244fccad79c7f2a7cbe31",files,fps,history_s:history/fps,method:"Four deterministic position-only predictors, fit separately on past 25 contiguous frames; all methods evaluated on identical windows requiring 72 future frames, origins separated by >=72 frames. Linear and quadratic derivatives anchored at last observed position. Macro averaging weights each track instance equally. No training on future observations.",summary:summarize(all),by_site:{crosswalk:summarize(all.filter(x=>x.clip.startsWith("intersection"))),shared_space:summarize(all.filter(x=>x.clip.startsWith("roundabout")))},limitations:"Convenience selection of nine relatively small pedestrian clips from two campus sites; no bicycle data, no independent generalization or learned thesis model. Filtered source positions may incorporate smoothing/future information upstream; not proven causal online sensor data. Windows share track context; no IID inference. Long-window eligibility selects longer tracks. No safety claims."};
}
const inputs={};for(const clip of ["intersection_01","intersection_02","intersection_03","intersection_13","intersection_14","intersection_15","roundabout_06","roundabout_08","roundabout_09"]){const path='data/trajectories_filtered/'+clip+'_traj_ped_filtered.csv';const r=await fetch('https://api.github.com/repos/dongfang-steven-yang/vci-dataset-dut/contents/'+path+'?ref=80b8c746833664cd1e5244fccad79c7f2a7cbe31');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();inputs[clip]={sha:j.sha,content:Buffer.from(j.content,'base64').toString('utf8')}}await mkdir('runs',{recursive:true});await writeFile('runs/dut_vru_benchmark.json',JSON.stringify(evaluate(inputs),null,2)+'\n');
