// Node 20+. Check source data terms; aggregate output only.
import {mkdir,writeFile} from 'node:fs/promises';
function experiment(maps,scenarios){
 const attrs=s=>Object.fromEntries([...s.matchAll(/([\w:]+)="([^"]*)"/g)].map(m=>[m[1],m[2]]));
 const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
 const med=a=>{const b=[...a].sort((a,b)=>a-b);return (b[Math.floor((b.length-1)/2)]+b[Math.ceil((b.length-1)/2)])/2};
 const angle=(a,b)=>Math.abs(Math.atan2(Math.sin(a-b),Math.cos(a-b)));
 function readRoads(xml){
  if(!xml.trim().endsWith("</OpenDRIVE>"))throw Error("Incomplete OpenDRIVE");
  const roads=[];
  for(const r of xml.matchAll(/<road\b([^>]*)>([\s\S]*?)<\/road>/g)){
   const h=attrs(r[1]), points=[], types={line:0,arc:0,spiral:0};
   const pv=r[2].match(/<planView>([\s\S]*?)<\/planView>/)?.[1];if(!pv)throw Error("Missing planView");
   for(const g of pv.matchAll(/<geometry\b([^>]*)>([\s\S]*?)<\/geometry>/g)){
    const a=attrs(g[1]),s=+a.s,L=+a.length;let x=+a.x,y=+a.y;const heading=+a.hdg;
    const type=g[2].match(/<(line|arc|spiral)\b([^>]*)\/>/);if(!type)throw Error("Unsupported geometry");
    const k=attrs(type[2]);types[type[1]]++;
    const k0=type[1]==="arc"?+k.curvature:type[1]==="spiral"?+k.curvStart:0;
    const k1=type[1]==="spiral"?+k.curvEnd:k0;
    if(![x,y,s,L,heading,k0,k1].every(Number.isFinite)||L<=0)throw Error("Bad geometry");
    const n=Math.ceil(L/.25),ds=L/n;
    if(!points.length)points.push({x,y,s,h:heading});
    else if(Math.hypot(points.at(-1).x-x,points.at(-1).y-y)>.1)throw Error("Reference line discontinuity");
    for(let i=1;i<=n;i++){const u=(i-.5)*ds,H=heading+k0*u+.5*(k1-k0)*u*u/L;x+=ds*Math.cos(H);y+=ds*Math.sin(H);const v=i*ds;points.push({x,y,s:s+v,h:heading+k0*v+.5*(k1-k0)*v*v/L})}
   }
   if(points.length<2)throw Error("Empty road");
   roads.push({id:h.id,junction:h.junction,length:+h.length,points,types});
  }
  return roads;
 }
 function project(p,road){
  let best=null;
  for(let i=1;i<road.points.length;i++){const a=road.points[i-1],b=road.points[i],dx=b.x-a.x,dy=b.y-a.y,den=dx*dx+dy*dy;if(!den)continue;
   const q=Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.y-a.y)*dy)/den)),x=a.x+q*dx,y=a.y+q*dy,H=Math.atan2(dy,dx),err=Math.hypot(p.x-x,p.y-y);
   if(!best||err<best.err)best={s:a.s+q*(b.s-a.s),t:-(p.x-x)*Math.sin(H)+(p.y-y)*Math.cos(H),err,h:H};
  }return best;
 }
 function world(road,s,t){
  const pts=road.points;let i=1;while(i<pts.length-1&&pts[i].s<s)i++;
  const a=pts[i-1],b=pts[i],q=(s-a.s)/(b.s-a.s),h=Math.atan2(b.y-a.y,b.x-a.x);
  return {x:a.x+q*(b.x-a.x)-t*Math.sin(h),y:a.y+q*(b.y-a.y)+t*Math.cos(h)};
 }
 const roads=Object.fromEntries(Object.entries(maps).map(([k,v])=>[k,readRoads(v.xml)]));
 const tracks=[];
 for(const sc of scenarios){
  for(const m of sc.xml.matchAll(/<Trajectory\b([^>]*)>([\s\S]*?)<\/Trajectory>/g)){
   const p=[...m[2].matchAll(/<Vertex\b([^>]*)>\s*<Position>\s*<WorldPosition\b([^>]*)\/>/g)].map(v=>{const a=attrs(v[1]),b=attrs(v[2]);return {time:+a.time,x:+b.x,y:+b.y,h:+b.h}});
   if(p.length<5||p.some(x=>!Object.values(x).every(Number.isFinite)))continue;
   const name=attrs(m[1]).name;
   if(!name?.includes("car_"))continue;
   if(p.some((v,i)=>i>0&&v.time<=p[i-1].time))continue;
   const len=p.slice(1).reduce((a,v,i)=>a+Math.hypot(v.x-p[i].x,v.y-p[i].y),0);if(len<5)continue;
   let best=null;
   for(const road of roads[sc.site]){
    if(road.junction!=="-1")continue;
    const q=p.map(v=>project(v,road)),s0=q[0].s,s1=q.at(-1).s,dir=Math.sign(s1-s0);
    if(Math.abs(s1-s0)<5||q.some(v=>v.s<.5||v.s>road.length-.5||v.err>20))continue;
    const alignment=mean(q.map((v,i)=>angle(v.h+(dir<0?Math.PI:0),p[i].h)));
    const monotonic=q.slice(1).filter((v,i)=>(v.s-q[i].s)*dir>=-.15).length/(q.length-1);
    if(alignment>.45||monotonic<.95)continue;
    const offset=med(q.map(v=>v.t)),spread=mean(q.map(v=>Math.abs(v.t-offset))),score=spread+.25*mean(q.map(v=>v.err))+alignment;
    if(!best||score<best.score)best={road,q,dir,alignment,offset,spread,score};
   }
   if(best)tracks.push({site:sc.site,id:sc.id,name,p,len,...best});
  }
 }
 const candidates=tracks.filter(x=>x.site==="cz_zlin").flatMap(a=>tracks.filter(b=>b.site==="jp_taito"&&a.dir===b.dir&&a.road.types.arc===0&&b.road.types.arc===0).map(b=>({a,b,score:a.score+b.score+Math.abs(a.len-b.len)/20}))).sort((a,b)=>a.score-b.score);
 // If no purely straight reference pair, use any qualifying pair; clearly mark.
 const all=tracks.filter(x=>x.site==="cz_zlin").flatMap(a=>tracks.filter(b=>b.site==="jp_taito"&&a.dir===b.dir).map(b=>({a,b,score:a.score+b.score+Math.abs(a.len-b.len)/20}))).sort((a,b)=>a.score-b.score);
 const pair=candidates[0]??all[0];if(!pair)throw Error("No suitable pair");
 const {a,b}=pair,as0=a.q[0].s,as1=a.q.at(-1).s,bs0=b.q[0].s,bs1=b.q.at(-1).s;
 const mapped=a.q.map((v,i)=>{const s=bs0+(v.s-as0)/(as1-as0)*(bs1-bs0),t=b.offset+(v.t-a.offset);if(s<0||s>b.road.length)throw Error("Mapped progress outside road");return {s,t,...world(b.road,s,t),time:a.p[i].time}});
 const errors=mapped.map(v=>{const q=project(v,b.road);return Math.hypot(q.s-v.s,q.t-v.t)});
 const length=mapped.slice(1).reduce((z,p,i)=>z+Math.hypot(p.x-mapped[i].x,p.y-mapped[i].y),0);
 const desc=o=>({site:o.site,scenario_id:o.id,road_id:o.road.id,track:o.name,vertices:o.p.length,reference_offset_m:o.offset,mean_abs_offset_deviation_m:o.spread,mean_heading_mismatch_rad:o.alignment,progress_m:Math.abs(o.q.at(-1).s-o.q[0].s),path_length_m:o.len});
 return {method:"Reference-line projection and normalized longitudinal progress between observed single-road track extents; transfer lateral deviations around target observed median offset. Line/arc/spiral reference curves integrated with <=0.25m steps; selection uses heading and monotonic progress. Target exemplar is used for adaptation, not independent validation.",maps:Object.fromEntries(Object.entries(maps).map(([k,v])=>[k,{path:v.path,blob_sha:v.sha,roads:roads[k].length,reference_segments:roads[k].reduce((z,r)=>z+Object.values(r.types).reduce((a,b)=>a+b,0),0)}])),scenarios:scenarios.map(({xml,...o})=>o),qualified_tracks_by_site:Object.fromEntries(Object.keys(maps).map(k=>[k,tracks.filter(t=>t.site===k).length])),source:desc(a),target_exemplar:desc(b),transfer:{vertices:mapped.length,path_length_m:length,progress_scale:(bs1-bs0)/(as1-as0),max_reference_roundtrip_error_m:Math.max(...errors),mean_reference_roundtrip_error_m:mean(errors),source_duration_s:a.p.at(-1).time-a.p[0].time},limitations:"Road reference only, no lane boundaries, driving direction legality, footprint, junction connectors, multi-agent interactions, or independent target validation. Roundtrip is numerical consistency, not physical accuracy. Source/target examples selected for fit; mapped path is generated, not observed."};
}
const spec={"cz_zlin":[2559,2899,113],"jp_taito":[2800,3816,6305]},maps={},scenarios=[];
async function get(path){const r=await fetch('https://api.github.com/repos/Drive1nsight/driveinsightD/contents/'+path+'?ref=84ae26819cd727d2a0c3a139a5ed09bd63f91c1e');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();return {path,sha:j.sha,xml:Buffer.from(j.content,'base64').toString('utf8')}}
for(const [site,ids] of Object.entries(spec)){maps[site]=await get('database/'+site+'/'+site+'.xodr');for(const id of ids)scenarios.push({site,id,...await get('database/'+site+'/'+id+'_scenario.xosc')})}
await mkdir('runs',{recursive:true});await writeFile('runs/opendrive_transfer.json',JSON.stringify(experiment(maps,scenarios),null,2)+'\n');
