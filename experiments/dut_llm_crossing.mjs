import {readFile,mkdir,writeFile} from 'node:fs/promises';
function evaluate(inputs,proposal){
 const parse=(o)=>{const a=o.content.trim().split(/\r?\n/),h=a.shift().split(",");return a.map(r=>Object.fromEntries(r.split(",").map((v,i)=>[h[i],v])))};
 const veh=parse(inputs.veh),ped=parse(inputs.ped),a=veh.find(r=>r.id===proposal.source.vehicle_id&&+r.frame===proposal.source.frame),b=ped.find(r=>r.id===proposal.source.pedestrian_id&&+r.frame===proposal.source.frame);
 if(!a||!b)throw Error("Observed source state missing");
 const v=veh.map(r=>Math.abs(+r.vel_est)).sort((a,b)=>a-b);
 if(!v.every(Number.isFinite))throw Error("Bad speed");
 const quant=q=>{const x=q*(v.length-1),i=Math.floor(x);return v[i]+(v[Math.ceil(x)]-v[i])*(x-i)};
 const variants=[{label:"observed",speed:+a.vel_est},...proposal.generation.vehicle_speed_quantiles.map(q=>({label:"empirical_q"+q,speed:quant(q)}))];
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1],R=proposal.generation.proximity_radius_m,H=proposal.generation.forecast_horizon_s;
 const r=[+b.x_est-+a.x_est,+b.y_est-+a.y_est];
 const results=variants.map(({label,speed})=>{
   const w=[+b.vx_est-speed*Math.cos(+a.psi_est),+b.vy_est-speed*Math.sin(+a.psi_est)],A=dot(w,w),B=2*dot(r,w),C=dot(r,r)-R*R;
   const tc=A>1e-12?Math.max(0,Math.min(H,-dot(r,w)/A)):0;
   let t=null;if(C<=0)t=0;else if(A>1e-12&&B<0&&B*B-4*A*C>=0){const u=(-B-Math.sqrt(B*B-4*A*C))/(2*A);if(u>=0&&u<=H)t=u;}
   return {label,vehicle_speed_mps:speed,minimum_predicted_center_separation_m:Math.hypot(r[0]+w[0]*tc,r[1]+w[1]*tc),time_to_closest_approach_s:tc,disc_entry_ttc_s:t};
 });
 return {scenario_id:proposal.scenario_id,source_commit:proposal.source.commit,source_blobs:Object.fromEntries(Object.entries(inputs).map(([k,o])=>[k,o.sha])),observed_frame:proposal.source.frame,initial_center_separation_m:Math.hypot(...r),pedestrian_speed_mps:Math.hypot(+b.vx_est,+b.vy_est),empirical_speed_rows:v.length,results,scope:"Counterfactual analytical predictions on measured initial conditions; no physical collisions, real AV controller, map feasibility, or legal compliance verified."};
}
const proposal=JSON.parse(await readFile(new URL('../scenarios/dut_llm_crossing_001.json',import.meta.url),'utf8'));const inputs={};for(const kind of ['ped','veh']){const path='data/trajectories_filtered/intersection_01_traj_'+kind+'_filtered.csv';const r=await fetch('https://api.github.com/repos/dongfang-steven-yang/vci-dataset-dut/contents/'+path+'?ref=80b8c746833664cd1e5244fccad79c7f2a7cbe31');if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();inputs[kind]={sha:j.sha,content:Buffer.from(j.content,'base64').toString('utf8')}}await mkdir('runs',{recursive:true});await writeFile('runs/dut_llm_crossing_001.json',JSON.stringify(evaluate(inputs,proposal),null,2)+'\n');
