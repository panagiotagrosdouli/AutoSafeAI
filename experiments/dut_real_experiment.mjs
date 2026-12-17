// Node.js 20+. Obtain permission for the source data before running.
import {mkdir, writeFile} from 'node:fs/promises';
function analyze(inputs) {
  const fps=23.98, dt=1/fps;
  const clips={};
  for(const [name,content] of Object.entries(inputs)){
    const lines=content.trim().split(/\r?\n/), keys=lines.shift().split(",");
    const clip=name.split("_traj_")[0], type=name.includes("_ped_")?"ped":"veh";
    const c=clips[clip]??={ped:[],veh:[]};
    for(const line of lines){
      const o=Object.fromEntries(line.split(",").map((v,i)=>[keys[i],v]));
      const v=type==="ped"?[+o.vx_est,+o.vy_est]:[+o.vel_est*Math.cos(+o.psi_est),+o.vel_est*Math.sin(+o.psi_est)];
      const row={id:o.id,f:+o.frame,x:+o.x_est,y:+o.y_est,vx:v[0],vy:v[1],speed:Math.hypot(...v)};
      if(!Object.values(row).slice(1).every(Number.isFinite))throw Error("Nonfinite observation");
      c[type].push(row);
    }
  }
  const group=(rows,key)=>{const m=new Map();for(const r of rows){const k=r[key];if(!m.has(k))m.set(k,[]);m.get(k).push(r)}return m};
  const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const pairs={},forecast={};
  for(const [clip,c] of Object.entries(clips)){
    const byFrame=group(c.ped,"f"), p=[], errors=[];
    for(const rows of group(c.ped,"id").values()){
      rows.sort((a,b)=>a.f-b.f);
      const m=new Map(rows.map(r=>[r.f,r]));
      let last=-Infinity;
      for(const r of rows){if(r.f-last<24)continue;const q=m.get(r.f+24);if(!q)continue;last=r.f;errors.push(Math.hypot(r.x+r.vx*24/fps-q.x,r.y+r.vy*24/fps-q.y))}
    }
    forecast[clip]={windows:errors.length,mean_endpoint_error_m:errors.length?mean(errors):null};
    for(const rows of group(c.veh,"id").values()){
      rows.sort((a,b)=>a.f-b.f);
      for(let i=1;i<rows.length;i+=24){
        const r=rows[i], prev=rows[i-1];
        if(r.f-prev.f!==1 || !byFrame.has(r.f))continue;
        let near=null,gap=Infinity;
        for(const q of byFrame.get(r.f)){const d=Math.hypot(q.x-r.x,q.y-r.y);if(d<gap){gap=d;near=q}}
        p.push({...r,gap,a:(r.speed-prev.speed)/dt,px:near.x,py:near.y,pvx:near.vx,pvy:near.vy});
      }
    }
    pairs[clip]=p;
  }
  const train=pairs.intersection_01,test=pairs.intersection_02;
  if(train.length<5||!test.length)throw Error("Not enough observed pairs");
  // Ridge with intercept; solve centered 2x2 normal equations, alpha=1.
  const mg=mean(train.map(r=>r.gap)),mv=mean(train.map(r=>r.speed)),ma=mean(train.map(r=>r.a));
  let gg=1,vv=1,gv=0,ga=0,va=0;
  for(const r of train){const g=r.gap-mg,v=r.speed-mv,a=r.a-ma;gg+=g*g;vv+=v*v;gv+=g*v;ga+=g*a;va+=v*a}
  const det=gg*vv-gv*gv,bg=(ga*vv-va*gv)/det,bv=(va*gg-ga*gv)/det,b0=ma-bg*mg-bv*mv;
  const pred=(g,v)=>b0+bg*g+bv*v;
  const residual=train.map(r=>r.a-pred(r.gap,r.speed)), lo=Math.min(...train.map(r=>r.a)),hi=Math.max(...train.map(r=>r.a));
  function run(mode){
    let state=42;const rnd=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state/4294967296};
    let count=0,sum=0;
    const N=1000;
    for(let i=0;i<N;i++){
      const r=test[Math.floor(rnd()*test.length)], noise=residual[Math.floor(rnd()*residual.length)];
      let x=r.x,y=r.y,px=r.px,py=r.py,v=r.speed, min=Math.hypot(x-px,y-py);
      const dx=r.vx/Math.max(v,1e-8),dy=r.vy/Math.max(v,1e-8);
      for(let j=0;j<40;j++){
        const gap=Math.hypot(x-px,y-py);
        let a=pred(gap,v)+noise;
        if(mode==="braking_baseline"&&gap<6)a=Math.min(a,-3);
        a=Math.max(mode==="human"?lo:Math.min(lo,-3),Math.min(hi,a));
        v=Math.max(0,v+a*.1);x+=dx*v*.1;y+=dy*v*.1;px+=r.pvx*.1;py+=r.pvy*.1;
        min=Math.min(min,Math.hypot(x-px,y-py));
      }
      count+=Number(min<=2);sum+=min;
    }
    const p=count/N,z=1.959963984540054,den=1+z*z/N,mid=(p+z*z/(2*N))/den,w=z*Math.sqrt(p*(1-p)/N+z*z/(4*N*N))/den;
    return {runs:N,events:count,conditional_event_fraction:p,wilson_95:[Math.max(0,mid-w),Math.min(1,mid+w)],mean_min_center_distance_m:sum/N};
  }
  return {source_commit:"80b8c746833664cd1e5244fccad79c7f2a7cbe31",data:"DUT real measured observations, no synthetic inputs",forecast:{horizon_s:24/fps,model:"constant velocity",by_recording:forecast},driver_model:{calibration_recording:"intersection_01",holdout_recording:"intersection_02",train_pairs:train.length,test_pairs:test.length,intercept:b0,gap_coefficient:bg,speed_coefficient:bv,holdout_accel_mae_mps2:mean(test.map(r=>Math.abs(r.a-pred(r.gap,r.speed))))},monte_carlo:{label:"SIMULATED counterfactual center-distance events, not physical collisions or observed crash rate",seed:42,threshold_m:2,horizon_s:4,dt_s:.1,braking_assumption:"if center separation <6m, request at least 3m/s² deceleration; not a measured AV",human:run("human"),braking_baseline:run("braking_baseline")},limitations:"Two clips from one site; small exploratory sample. Constant-heading vehicle, constant-velocity VRU, no map or footprints; intervals represent simulation sampling only. Do not extrapolate to real collision risk."};
}
const inputs={};
for(const clip of ['intersection_01','intersection_02'])for(const kind of ['ped','veh']){
  const name=clip+'_traj_'+kind+'_filtered.csv';
  const url='https://raw.githubusercontent.com/dongfang-steven-yang/vci-dataset-dut/80b8c746833664cd1e5244fccad79c7f2a7cbe31/data/trajectories_filtered/'+name;
  const r=await fetch(url); if(!r.ok)throw Error('HTTP '+r.status); inputs[name]=await r.text();
}
await mkdir('runs',{recursive:true});
await writeFile('runs/dut_executed_experiment.json',JSON.stringify(analyze(inputs),null,2)+'\n');
