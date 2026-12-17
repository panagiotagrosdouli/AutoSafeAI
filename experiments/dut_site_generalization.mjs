import {mkdir,writeFile} from 'node:fs/promises';
function evaluate(inputs){
 const fps=23.98,H=72,history=24,mean=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null,norm=a=>Math.hypot(...a);
 const windows=[],files=[];
 for(const [clip,o] of Object.entries(inputs)){
  const lines=o.content.trim().split(/\r?\n/),keys=lines.shift().split(","),tracks=new Map();const start=windows.length;
  for(const line of lines){const a=Object.fromEntries(line.split(",").map((v,i)=>[keys[i],v])),f=+a.frame,p=[+a.x_est,+a.y_est];if(![f,...p].every(Number.isFinite))throw Error("Nonfinite");if(!tracks.has(a.id))tracks.set(a.id,new Map());if(tracks.get(a.id).has(f))throw Error("Duplicate");tracks.get(a.id).set(f,p)}
  for(const [id,t] of tracks){let prev=-Infinity;for(const f of [...t.keys()].sort((a,b)=>a-b)){if(f-prev<H)continue;const past=Array.from({length:history+1},(_,i)=>t.get(f-history+i)),future=Array.from({length:H},(_,i)=>t.get(f+i+1));if(past.some(p=>!p)||future.some(p=>!p))continue;prev=f;const p=past.at(-1),v=p.map((x,k)=>(x-past[0][k])*fps/history),speed=norm(v),c=speed>1e-6?v[0]/speed:1,s=speed>1e-6?v[1]/speed:0;const res=future.map((q,i)=>{const a=q[0]-p[0]-v[0]*(i+1)/fps,b=q[1]-p[1]-v[1]*(i+1)/fps;return [c*a+s*b,-s*a+c*b]});windows.push({clip,id,site:clip.startsWith("intersection")?"crosswalk":"shared_space",res})}}
  files.push({clip,blob_sha:o.sha,rows:lines.length,agents:tracks.size,windows:windows.length-start});
 }
 const directions=[];
 for(const source of ["crosswalk","shared_space"]){const target=source==="crosswalk"?"shared_space":"crosswalk",tr=windows.filter(w=>w.site===source),te=windows.filter(w=>w.site===target);if(!tr.length||!te.length)throw Error("Empty split");
 const mu=Array.from({length:H},(_,i)=>[0,1].map(k=>mean(tr.map(w=>w.res[i][k]))));
 const groups=[...new Set(te.map(w=>w.clip+":"+w.id))];
 const result=[];
 for(const h of [24,48,72]){const rows=te.map(w=>{const cv=w.res.slice(0,h).map(norm),fit=w.res.slice(0,h).map((p,i)=>norm([p[0]-mu[i][0],p[1]-mu[i][1]]));return {group:w.clip+":"+w.id,cv_ade:mean(cv),cv_fde:cv.at(-1),fit_ade:mean(fit),fit_fde:fit.at(-1)}});const macro=k=>mean(groups.map(g=>mean(rows.filter(r=>r.group===g).map(r=>r[k]))));result.push({horizon_s:h/fps,cv_macro_ade_m:macro("cv_ade"),learned_macro_ade_m:macro("fit_ade"),cv_macro_fde_m:macro("cv_fde"),learned_macro_fde_m:macro("fit_fde"),paired_macro_ade_delta_m:macro("fit_ade")-macro("cv_ade")})}
 directions.push({source,target,train_windows:tr.length,test_windows:te.length,test_tracks:groups.length,metrics:result});
 }
 return {source_commit:"80b8c746833664cd1e5244fccad79c7f2a7cbe31",files,directions,method:"Leave-one-location-out empirical mean residual forecast, learned exclusively from the other site. Identical 25-frame history and 72-frame future contiguous windows, 72-frame origin stride. Residuals in observed heading coordinates; track-macro ADE/FDE. No tuning or calibration on target.",limitations:"Nine convenience-selected clips previously analyzed; location-disjoint fit/test does not imply a fresh blind evaluation. Only two sites, filtered pedestrian positions, no independent dataset, no significance test, no neural models evaluated in this report."}
}
const inputs={};for(const clip of ["intersection_01","intersection_02","intersection_03","intersection_13","intersection_14","intersection_15","roundabout_06","roundabout_08","roundabout_09"]){const path='data/trajectories_filtered/'+clip+'_traj_ped_filtered.csv';const r=await fetch('https://api.github.com/repos/dongfang-steven-yang/vci-dataset-dut/contents/'+path+'?ref=80b8c746833664cd1e5244fccad79c7f2a7cbe31');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();inputs[clip]={sha:j.sha,content:Buffer.from(j.content,'base64').toString('utf8')}}await mkdir('runs',{recursive:true});await writeFile('runs/dut_site_generalization.json',JSON.stringify(evaluate(inputs),null,2)+'\n');
