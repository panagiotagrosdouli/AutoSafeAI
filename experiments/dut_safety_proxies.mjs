// Node 20+. Read source data terms before downloading.
import {mkdir,writeFile} from 'node:fs/promises';
function analyze(inputs){
 const fps=23.98,H=5, radii=[1,2,3],zoneRadius=1;
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1], sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],cross=(a,b)=>a[0]*b[1]-a[1]*b[0],norm=a=>Math.hypot(...a);
 const clips={};
 for(const [name,o] of Object.entries(inputs)){
   const rows=o.content.trim().split(/\r?\n/),keys=rows.shift().split(","),clip=name.split("_traj_")[0],kind=name.includes("_ped_")?"ped":"veh";
   const c=clips[clip]??={ped:new Map(),veh:new Map()};
   for(const line of rows){const a=Object.fromEntries(line.split(",").map((v,i)=>[keys[i],v]));
     const vel=kind==="ped"?[+a.vx_est,+a.vy_est]:[+a.vel_est*Math.cos(+a.psi_est),+a.vel_est*Math.sin(+a.psi_est)];
     const p={f:+a.frame,t:+a.frame/fps,p:[+a.x_est,+a.y_est],v:vel};
     if(![p.f,...p.p,...p.v].every(Number.isFinite))throw Error("Nonfinite input");
     if(!c[kind].has(a.id))c[kind].set(a.id,[]);c[kind].get(a.id).push(p);
   }
 }
 function ttc(r,v,R){const a=dot(v,v),b=2*dot(r,v),c=dot(r,r)-R*R;if(c<=0)return 0;if(a<1e-12||b>=0)return null;const d=b*b-4*a*c;if(d<0)return null;const t=(-b-Math.sqrt(d))/(2*a);return t>=0&&t<=H?t:null;}
 function crossings(a,b){const pts=[];for(let i=1;i<a.length;i++){if(a[i].f-a[i-1].f!==1)continue;const p=a[i-1].p,u=sub(a[i].p,p);for(let j=1;j<b.length;j++){if(b[j].f-b[j-1].f!==1)continue;const q=b[j-1].p,v=sub(b[j].p,q),d=cross(u,v);if(Math.abs(d)<1e-10)continue;const w=sub(q,p),s=cross(w,v)/d,t=cross(w,u)/d;if(s<0||s>1||t<0||t>1)continue;const c=[p[0]+s*u[0],p[1]+s*u[1]];if(!pts.some(x=>norm(sub(x,c))<.25))pts.push(c)}}return pts;}
 function occupancy(track,center){
   const parts=[];for(let i=1;i<track.length;i++){
     const a=track[i-1],b=track[i];if(b.f-a.f!==1)continue;
     const r=sub(a.p,center),v=sub(b.p,a.p),A=dot(v,v),B=2*dot(r,v),C=dot(r,r)-zoneRadius**2;
     let lo=0,hi=1;if(A<1e-12){if(C>0)continue;}else{const d=B*B-4*A*C;if(d<0)continue;lo=Math.max(0,(-B-Math.sqrt(d))/(2*A));hi=Math.min(1,(-B+Math.sqrt(d))/(2*A));if(hi<lo)continue;}
     const part=[a.t+lo*(b.t-a.t),a.t+hi*(b.t-a.t)];if(parts.length&&part[0]-parts.at(-1)[1]<1e-8)parts.at(-1)[1]=part[1];else parts.push(part);
   }
   // Require each interval to have observed consecutive samples outside the zone on both sides.
   return parts.filter(([s,e])=>track.some((r,i)=>i+1<track.length&&track[i+1].f-r.f===1&&r.t<=s&&track[i+1].t>=s&&norm(sub(r.p,center))>=zoneRadius-1e-8)&&track.some((r,i)=>i>0&&r.f-track[i-1].f===1&&track[i-1].t<=e&&r.t>=e&&norm(sub(r.p,center))>=zoneRadius-1e-8)&&s>track[0].t+1e-8&&e<track.at(-1).t-1e-8);
 }
 const result=[],candidates=[];
 for(const [clip,c] of Object.entries(clips)){
  const allPairs=[];
  for(const [vid,v] of c.veh){v.sort((a,b)=>a.f-b.f);for(const [pid,p] of c.ped){p.sort((a,b)=>a.f-b.f);
    const lookup=new Map(p.map(r=>[r.f,r])),common=v.filter(r=>lookup.has(r.f));if(!common.length)continue;
    const minT=Object.fromEntries(radii.map(R=>[R,null]));let minDist=Infinity,best=null,qual=0;
    for(const a of common){const b=lookup.get(a.f),r=sub(b.p,a.p),rv=sub(b.v,a.v),dist=norm(r);if(dist<minDist)minDist=dist;
      for(const R of radii){const t=ttc(r,rv,R);if(t!==null&&(minT[R]===null||t<minT[R]))minT[R]=t;if(R===2&&t!==null&&t>0&&(!best||t<best.ttc_s))best={clip,vehicle_id:vid,pedestrian_id:pid,frame:a.f,ttc_s:t,center_distance_m:dist,vehicle_speed_mps:norm(a.v),pedestrian_speed_mps:norm(b.v)};}
    }
    const points=crossings(v,p);let minPet=null,overlap=0,complete=0;
    for(const point of points){const x=occupancy(v,point),y=occupancy(p,point);for(const a of x)for(const b of y){complete++;const gap=Math.max(b[0]-a[1],a[0]-b[1]);if(gap<0)overlap++;else if(minPet===null||gap<minPet)minPet=gap;}}
    allPairs.push({vehicle_id:vid,pedestrian_id:pid,common_frames:common.length,min_center_distance_m:minDist,min_disc_entry_ttc_s:minT,min_zone_pet_s:minPet,complete_zone_interval_pairs:complete,overlapping_zone_interval_pairs:overlap});
    if(best)candidates.push(best);
  }}
  result.push({clip,pairs:allPairs.length,synchronous_pair_frames:allPairs.reduce((a,b)=>a+b.common_frames,0),min_observed_center_distance_m:Math.min(...allPairs.map(p=>p.min_center_distance_m)),ttc_pairs_by_radius:Object.fromEntries(radii.map(R=>[R,allPairs.filter(p=>p.min_disc_entry_ttc_s[R]!==null).length])),pairs_with_complete_zone_occupancy:allPairs.filter(p=>p.complete_zone_interval_pairs>0).length,pairs_with_nonoverlap_pet:allPairs.filter(p=>p.min_zone_pet_s!==null).length,min_zone_pet_s:allPairs.filter(p=>p.min_zone_pet_s!==null).reduce((a,p)=>a===null?p.min_zone_pet_s:Math.min(a,p.min_zone_pet_s),null),pairs_detail:allPairs});
 }
 return {source_commit:"80b8c746833664cd1e5244fccad79c7f2a7cbe31",files:Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.sha])),fps,horizon_s:H,disc_center_radii_m:radii,pet_zone_radius_m:zoneRadius,recordings:result,scenario_candidates:candidates.sort((a,b)=>a.ttc_s-b.ttc_s).slice(0,5),definitions:{ttc:"Time until relative constant-velocity center separation enters an assumed radius, limited to 5s. Not physical footprint TTC. Zero means already inside radius.",pet:"Nonnegative time between complete center-occupancy intervals in a 1m circle around geometric path crossing. Overlapping intervals separate; missing complete observations excluded. Not footprint PET or FHWA SSAM implementation.",drac:"Not estimated: verified longitudinal following geometry and bumper gaps unavailable."},limitations:"Filtered estimated trajectories from two clips of one site. Proxy parameters chosen for sensitivity analysis, not validated collision envelopes. No crash probability; no causal claims."};
}
const inputs={};
for(const clip of ['intersection_01','intersection_02'])for(const kind of ['ped','veh']){
 const name=clip+'_traj_'+kind+'_filtered.csv';
 const r=await fetch('https://api.github.com/repos/dongfang-steven-yang/vci-dataset-dut/contents/data/trajectories_filtered/'+name+'?ref=80b8c746833664cd1e5244fccad79c7f2a7cbe31');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();inputs[name]={sha:j.sha,content:Buffer.from(j.content,'base64').toString('utf8')};
}
await mkdir('runs',{recursive:true});await writeFile('runs/dut_safety_proxies.json',JSON.stringify(analyze(inputs),null,2)+'\n');
