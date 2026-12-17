// Node 20+. Read source data terms first. Outputs aggregate metrics only.
import {mkdir,writeFile} from 'node:fs/promises';
function run(inputs){
 const attr=(s,k)=>s.match(new RegExp('\\b'+k+'="([^"]*)"'))?.[1];
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 const quant=(a,q)=>{const s=[...a].sort((a,b)=>a-b),i=q*(s.length-1);return s[Math.floor(i)]+(s[Math.ceil(i)]-s[Math.floor(i)])*(i%1)};
 const records=inputs.map(o=>{
   if(!o.xml.trim().endsWith("</OpenSCENARIO>"))throw Error("Incomplete XML "+o.path);
   const tracks=[];
   for(const t of o.xml.matchAll(/<Trajectory\b([^>]*)>([\s\S]*?)<\/Trajectory>/g)){
     const vs=[...t[2].matchAll(/<Vertex\b([^>]*)>\s*<Position>\s*<WorldPosition\b([^>]*)\/>/g)].map(v=>[+attr(v[1],"time"),+attr(v[2],"x"),+attr(v[2],"y")]);
     if(vs.length<3||vs.some(v=>!v.every(Number.isFinite)))continue;
     let dist=0;
     for(let i=1;i<vs.length;i++){const dt=vs[i][0]-vs[i-1][0];if(dt<=0)throw Error("Nonpositive timestamp step");dist+=Math.hypot(vs[i][1]-vs[i-1][1],vs[i][2]-vs[i-1][2])}
     const duration=vs.at(-1)[0]-vs[0][0];if(duration<1)continue;
     tracks.push({name:attr(t[1],"name"),speed:dist/duration,duration,vertices:vs.length});
   }
   if(!tracks.length)throw Error("No usable trajectories "+o.path);
   return {site:o.site,id:o.id,path:o.path,blob_sha:o.sha,metadata_blob_sha:o.meta_sha,camera:o.camera,date:o.date,road:o.road,tracks};
 });
 const sites=[...new Set(records.map(r=>r.site))],groups={};
 for(const site of sites){const r=records.filter(x=>x.site===site); const train=r.slice(0,-1),test=r.slice(-1);const speeds=a=>a.flatMap(x=>x.tracks.map(t=>t.speed));const a=speeds(train),b=speeds(test);groups[site]={train:a,test:b,summary:{train_scenarios:train.map(x=>x.id),test_scenarios:test.map(x=>x.id),train_tracks:a.length,test_tracks:b.length,mean_train_speed_mps:mean(a),mean_test_speed_mps:mean(b)}};}
 const qs=Array.from({length:19},(_,i)=>(i+1)/20);
 const transfers=[];
 for(const a of sites)for(const b of sites)if(a!==b){
   const src=groups[a],dst=groups[b];
   const percentile=(xs,v)=> (xs.filter(x=>x<v).length+.5*xs.filter(x=>x===v).length)/xs.length;
   const mapped=src.test.map(v=>quant(dst.train,percentile(src.train,v)));
   const error=(x,y)=>mean(qs.map(q=>Math.abs(quant(x,q)-quant(y,q))));
   transfers.push({source:a,target:b,source_holdout_tracks:src.test.length,target_holdout_tracks:dst.test.length,unadapted_quantile_mae_mps:error(src.test,dst.test),adapted_quantile_mae_mps:error(mapped,dst.test)});
 }
 return {method:"Per-track path-length/time speed from world-position vertices; empirical quantile mapping trained on two scenarios per site, evaluated on one separate scenario per site. 19 quantiles 0.05..0.95. All trajectory categories pooled; not matched individual drivers. Convenience sample selected by small file size, not representative; overlapping recordings not ruled out; no full geometry transfer or law assessment.",source_commit:"84ae26819cd727d2a0c3a139a5ed09bd63f91c1e",sites:Object.fromEntries(sites.map(s=>[s,groups[s].summary])),files:records.map(({tracks,...r})=>({...r,tracks:tracks.length,vertices:tracks.reduce((a,t)=>a+t.vertices,0)})),transfers};
}
const ids={"cz_zlin":[2559,2899,113],"jp_taito":[2800,3816,6305]};
const inputs=[];
for(const [site,ls] of Object.entries(ids))for(const id of ls){
 const path=`database/${site}/${id}_scenario.xosc`;
 const base='https://api.github.com/repos/Drive1nsight/driveinsightD/contents/';
 async function read(p){const r=await fetch(base+p+'?ref=84ae26819cd727d2a0c3a139a5ed09bd63f91c1e');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();return {sha:j.sha,content:Buffer.from(j.content,'base64').toString('utf8')}}
 const a=await read(path),b=await read(path.replace('.xosc','_metadata.json')),m=JSON.parse(b.content);
 inputs.push({site,id,path,sha:a.sha,meta_sha:b.sha,camera:m.camera_name,date:m.datetime_utc,road:m.road_description?.road_name,xml:a.content});
}
await mkdir('runs',{recursive:true});await writeFile('runs/driveinsight_transfer.json',JSON.stringify(run(inputs),null,2)+'\n');
