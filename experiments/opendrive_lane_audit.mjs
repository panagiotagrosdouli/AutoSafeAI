import {mkdir,writeFile} from 'node:fs/promises';
function audit(maps,scenarios){
 const attrs=s=>Object.fromEntries([...s.matchAll(/([\w:]+)="([^"]*)"/g)].map(m=>[m[1],m[2]])), mean=a=>a.length?a.reduce((s,v)=>s+v,0)/a.length:null;
 const poly=(r,u)=>+r.a+(+r.b)*u+(+r.c)*u*u+(+r.d)*u*u*u;
 const records=(s,tag)=>[...s.matchAll(new RegExp("<"+tag+"\\b([^>]*)\\/>","g"))].map(x=>attrs(x[1]));
 function roads(xml){return [...xml.matchAll(/<road\b([^>]*)>([\s\S]*?)<\/road>/g)].map(r=>{
  const a=attrs(r[1]),pts=[],pv=r[2].match(/<planView>([\s\S]*?)<\/planView>/)[1];
  for(const g of pv.matchAll(/<geometry\b([^>]*)>([\s\S]*?)<\/geometry>/g)){
   const z=attrs(g[1]),L=+z.length,s=+z.s,h=+z.hdg;let x=+z.x,y=+z.y;
   const typ=g[2].match(/<(line|arc|spiral)\b([^>]*)\/>/);if(!typ)throw Error("unsupported reference geometry");
   const q=attrs(typ[2]),k0=typ[1]==="arc"?+q.curvature:typ[1]==="spiral"?+q.curvStart:0,k1=typ[1]==="spiral"?+q.curvEnd:k0,n=Math.ceil(L/.25),ds=L/n;
   if(!pts.length)pts.push({x,y,s});
   else if(Math.hypot(x-pts.at(-1).x,y-pts.at(-1).y)>.1)throw Error("discontinuous");
   for(let j=1;j<=n;j++){const u=(j-.5)*ds,H=h+k0*u+.5*(k1-k0)*u*u/L;x+=ds*Math.cos(H);y+=ds*Math.sin(H);pts.push({x,y,s:s+j*ds})}
  }
  const lanes=r[2].match(/<lanes>([\s\S]*?)<\/lanes>/)?.[1];if(!lanes)throw Error("missing lanes");
  const offsets=records(lanes,"laneOffset");
  const sections=[...lanes.matchAll(/<laneSection\b([^>]*)>([\s\S]*?)<\/laneSection>/g)].map(z=>{
   const lanes=[];for(const m of z[2].matchAll(/<lane\b([^>]*)>([\s\S]*?)<\/lane>/g)){const v=attrs(m[1]);if(+v.id===0)continue;lanes.push({id:+v.id,type:v.type,widths:records(m[2],"width"),borders:records(m[2],"border")})}
   return {s:+attrs(z[1]).s,lanes};
  });
  return {id:a.id,junction:a.junction,length:+a.length,pts,offsets,sections};
 })}
 function project(p,r){let best=null;for(let i=1;i<r.pts.length;i++){const a=r.pts[i-1],b=r.pts[i],dx=b.x-a.x,dy=b.y-a.y,d=dx*dx+dy*dy;if(d===0)continue;const q=Math.min(1,Math.max(0,((p.x-a.x)*dx+(p.y-a.y)*dy)/d)),x=a.x+q*dx,y=a.y+q*dy,h=Math.atan2(dy,dx),err=Math.hypot(p.x-x,p.y-y);if(!best||err<best.err)best={s:a.s+q*(b.s-a.s),t:-(p.x-x)*Math.sin(h)+(p.y-y)*Math.cos(h),h,err}}return best}
 function world(r,s,t){const p=r.pts;let i=1;while(i<p.length-1&&p[i].s<s)i++;const a=p[i-1],b=p[i],q=(s-a.s)/(b.s-a.s),h=Math.atan2(b.y-a.y,b.x-a.x);return {x:a.x+q*(b.x-a.x)-t*Math.sin(h),y:a.y+q*(b.y-a.y)+t*Math.cos(h)}}
 function bounds(r,s){const off=r.offsets.filter(x=>+x.s<=s+1e-8).at(-1),center=off?poly(off,s-+off.s):0,sec=r.sections.filter(x=>x.s<=s+1e-8).at(-1);if(!sec)return [];
  const result=[];for(const sign of [-1,1]){let t=center;for(const l of sec.lanes.filter(l=>Math.sign(l.id)===sign).sort((a,b)=>Math.abs(a.id)-Math.abs(b.id))){const u=s-sec.s,w=l.widths.filter(x=>+x.sOffset<=u+1e-8).at(-1);if(!w||l.borders.length)return [];const width=poly(w,u-+w.sOffset);if(!Number.isFinite(width)||width<-.00001)return [];const next=t+sign*Math.max(0,width);result.push({id:l.id,type:l.type,lo:Math.min(t,next),hi:Math.max(t,next)});t=next;}}return result}
 const rs=Object.fromEntries(Object.entries(maps).map(([k,v])=>[k,roads(v.xml)]));const tracks=[];let total=0;
 for(const sc of scenarios)for(const m of sc.xml.matchAll(/<Trajectory\b([^>]*)>([\s\S]*?)<\/Trajectory>/g)){const name=attrs(m[1]).name;if(!name?.includes("car_"))continue;total++;const p=[...m[2].matchAll(/<Vertex\b([^>]*)>\s*<Position>\s*<WorldPosition\b([^>]*)\/>/g)].map(v=>{const a=attrs(v[1]),b=attrs(v[2]);return {time:+a.time,x:+b.x,y:+b.y,h:+b.h}});if(p.length<5||p.some(x=>!Object.values(x).every(Number.isFinite)))continue;let best=null;
  for(const r of rs[sc.site]){if(r.junction!=="-1")continue;const q=p.map(v=>project(v,r)),dir=Math.sign(q.at(-1).s-q[0].s);if(Math.abs(q.at(-1).s-q[0].s)<5||q.some(v=>v.s<.5||v.s>r.length-.5||v.err>20))continue;const align=mean(q.map((v,i)=>Math.abs(Math.atan2(Math.sin(v.h+(dir<0?Math.PI:0)-p[i].h),Math.cos(v.h+(dir<0?Math.PI:0)-p[i].h)))));if(align>.45||q.slice(1).filter((v,i)=>(v.s-q[i].s)*dir>=-.15).length/(q.length-1)<.95)continue;const offset=[...q.map(v=>v.t)].sort((a,b)=>a-b),med=(offset[Math.floor((offset.length-1)/2)]+offset[Math.ceil((offset.length-1)/2)])/2;const score=mean(q.map(v=>Math.abs(v.t-med)))+.25*mean(q.map(v=>v.err))+align;if(!best||score<best.score)best={r,q,dir,score};}
  if(!best)continue;
  const lane=best.q.map(v=>bounds(best.r,v.s).find(l=>v.t>=l.lo&&v.t<=l.hi)??null);const good=lane.every(l=>l&&l.type==="driving"&&l.id===lane[0].id);
  tracks.push({site:sc.site,scenario:sc.id,name,p,...best,lane,good});
 }
 const detail=tracks.map(t=>({site:t.site,scenario:t.scenario,track:t.name,road_id:t.r.id,vertices:t.p.length,driving_center_vertices:t.lane.filter(l=>l?.type==="driving").length,single_driving_lane:t.good,lane_ids:[...new Set(t.lane.map(l=>l?.id??null))],lane_types:[...new Set(t.lane.map(l=>l?.type??null))]}));
 // Audit original transferred track, then use measured target lane center and relative source lane fraction only if eligible.
 const a=tracks.find(t=>t.site==="cz_zlin"&&t.name==="Trajectory_track_car_2581.0"),b=tracks.find(t=>t.site==="jp_taito"&&t.name==="Trajectory_track_car_6376.0");
 let transfer={status:"not_evaluated",reason:"Original pair missing or not wholly in a single driving lane"};
 if(a&&b&&a.good&&b.good){const s0=a.q[0].s,s1=a.q.at(-1).s,t0=b.q[0].s,t1=b.q.at(-1).s;const mapped=a.q.map((v,i)=>{const s=t0+(v.s-s0)/(s1-s0)*(t1-t0),source=a.lane[i],target=bounds(b.r,s).find(l=>l.id===b.lane[0].id&&l.type==="driving");if(!target||target.hi-target.lo<=0||source.hi-source.lo<=0)throw Error("lane missing");const frac=(v.t-source.lo)/(source.hi-source.lo),t=target.lo+frac*(target.hi-target.lo);const xy=world(b.r,s,t),back=project(xy,b.r),l=bounds(b.r,back.s).find(l=>l.id===target.id);return {margin:Math.min(back.t-l.lo,l.hi-back.t),error:Math.hypot(back.s-s,back.t-t),...xy}});transfer={status:"executed",vertices:mapped.length,min_center_margin_m:Math.min(...mapped.map(v=>v.margin)),center_inside_vertices:mapped.filter(v=>v.margin>=-1e-6).length,max_roundtrip_error_m:Math.max(...mapped.map(v=>v.error)),path_length_m:mapped.slice(1).reduce((s,v,i)=>s+Math.hypot(v.x-mapped[i].x,v.y-mapped[i].y),0),source_lane:a.lane[0].id,target_lane:b.lane[0].id};}
 return {source_commit:"84ae26819cd727d2a0c3a139a5ed09bd63f91c1e",maps:Object.fromEntries(Object.entries(maps).map(([k,v])=>[k,{path:v.path,sha:v.sha}])),scenarios:scenarios.map(({xml,...o})=>o),total_car_trajectory_instances:total,matched_single_road_tracks:tracks.length,matched_tracks:detail,lane_fraction_transfer:transfer,method:"0.25m sampled reference projection; OpenDRIVE laneOffset and lane width cubic records evaluated at longitudinal position, signed lane accumulation; border-only lane representations unsupported. Selected same single-road heading/monotonic filters as original transfer. Lane-fraction mapping uses the original source/target pair only if centers remain in one driving lane.",limitations:"Center position not footprint; map accuracy and legal direction not verified. No multi-road or junction routing, no closed-loop neural controller on this map. Source and target clips selected previously; not independent validation. No DUT map available."}
}
const spec={"cz_zlin":[2559,2899,113],"jp_taito":[2800,3816,6305]},maps={},scenarios=[];async function get(path){const r=await fetch('https://api.github.com/repos/Drive1nsight/driveinsightD/contents/'+path+'?ref=84ae26819cd727d2a0c3a139a5ed09bd63f91c1e');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();return {path,sha:j.sha,xml:Buffer.from(j.content,'base64').toString('utf8')}}for(const [site,ids] of Object.entries(spec)){maps[site]=await get('database/'+site+'/'+site+'.xodr');for(const id of ids)scenarios.push({site,id,...await get('database/'+site+'/'+id+'_scenario.xosc')})}await mkdir('runs',{recursive:true});await writeFile('runs/opendrive_lane_audit.json',JSON.stringify(audit(maps,scenarios),null,2)+'\n');
