"use strict";
const $=id=>document.getElementById(id);
const fmt=(n,d=3)=>n===null||n===undefined?"Not available":typeof n==="number"?n.toLocaleString("en-US",{maximumFractionDigits:d}):String(n);
function node(tag,text){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e}
function table(id,headers,rows){const el=$(id);el.replaceChildren();const head=node("thead"),tr=node("tr");headers.forEach(x=>tr.append(node("th",x)));head.append(tr);el.append(head);const body=node("tbody");rows.forEach(row=>{const r=node("tr");row.forEach(x=>r.append(node("td",fmt(x))));body.append(r)});el.append(body)}
function card(label,value){const e=node("div");e.className="kpi";e.append(node("strong",fmt(value)),node("span",label));$("kpis").append(e)}
const names=["dut_observed_summary","dut_safety_proxies","driveinsight_transfer","opendrive_transfer","dut_executed_experiment","dut_llm_crossing_001","dut_vru_benchmark","dut_probabilistic","dut_external_risk","neural_vru_verified","neural_risk_verified","esmini_feedback_verified","esmini_expanded_verified","opendrive_lane_audit","dut_site_generalization"];
async function read(name){const r=await fetch("../reports/"+name+".json");if(!r.ok)throw Error(name+": HTTP "+r.status);return r.json()}
async function main(){
 const [obs,safety,transfer,geo,mc,scenario,benchmark,prob,external,neural,nrisk,feedback,expanded,lane,sitegen]=await Promise.all(names.map(read));
 card("Observed DUT rows",obs.files.reduce((a,f)=>a+f.rows,0));card("Vehicle–pedestrian pairs",safety.recordings.reduce((a,r)=>a+r.pairs,0));card("OpenSCENARIO track instances",transfer.files.reduce((a,r)=>a+r.tracks,0));card("Monte Carlo runs",mc.monte_carlo.human.runs+mc.monte_carlo.braking_baseline.runs+prob.risk.runs+external.total_mc_draws+nrisk.total_draws);
 table("observations",["Source CSV","Rows","Agents","Mean speed (m/s)"],obs.files.map(f=>[f.path.split("/").pop(),f.rows,f.agents,f.mean_speed_mps]));
 function bars(){const R=$("radius").value,e=$("safety");e.replaceChildren();const box=node("div");box.className="bars";for(const r of safety.recordings){const row=node("div");row.className="barrow";const track=node("div");track.className="track";const fill=node("div");fill.className="bar";const count=r.ttc_pairs_by_radius[R];fill.style.width=(100*count/r.pairs)+"%";track.append(fill);row.append(node("span",r.clip),track,node("span",count+"/"+r.pairs));box.append(row)}e.append(box)}
 $("radius").addEventListener("change",bars);bars();
 table("pet",["Recording","Min center distance (m)","Pairs with complete PET","Min PET proxy (s)"],safety.recordings.map(r=>[r.clip,r.min_observed_center_distance_m,r.pairs_with_nonoverlap_pet,r.min_zone_pet_s]));
 table("transfer",["Source","Target","Unadapted quantile MAE (m/s)","Adapted quantile MAE (m/s)"],transfer.transfers.map(r=>[r.source,r.target,r.unadapted_quantile_mae_mps,r.adapted_quantile_mae_mps]));
 $("geometry").append(node("p","Reference-line transfer: "+fmt(geo.transfer.vertices)+" generated points, "+fmt(geo.transfer.path_length_m)+" m mapped path. Not independently validated."));
 table("forecast",["Recording","Forecast windows","Mean endpoint error (m)"],Object.entries(mc.forecast.by_recording).map(([k,v])=>[k,v.windows,v.mean_endpoint_error_m]));
 table("benchmark",["Method","Horizon (s)","Windows","Track-macro ADE (m)","Track-macro FDE (m)"],benchmark.summary.map(r=>[r.method,r.horizon_s,r.windows,r.track_macro_ade_m,r.track_macro_fde_m]));
 $("neural_summary").append(node("p",fmt(neural.windows.train)+" train windows / "+fmt(neural.windows.validation)+" validation / "+fmt(neural.windows.test)+" test."));
 table("neural_table",["Model","Horizon (s)","Track-macro ADE (m)","Track-macro FDE (m)","ADE seed SD (m)"],neural.summary.map(r=>[r.model,r.horizon_s,r.track_macro_ade_m_mean,r.track_macro_fde_m_mean,r.track_macro_ade_m_seed_sd]));
 $("neuralrisk").append(node("p",fmt(nrisk.total_draws)+" verified draws; "+fmt(nrisk.eligible_interactions)+" matched states."));
 table("neuralrisk_table",["Model","Radius (m)","Positive observed","Brier score"],nrisk.models.flatMap(m=>m.risk.map(r=>[m.model,r.radius_m,r.observed_positive,r.brier])));
 table("neuralcoverage",["Model","Calibration tracks","Radius (m)","Window coverage","Track coverage"],nrisk.models.map(m=>[m.model,m.calibration.calibration_tracks,m.calibration.radius_m,fmt(100*m.calibration.test_window_coverage,2)+"%",fmt(100*m.calibration.test_track_coverage,2)+"%"]));
 $("probability").append(node("p","Training / calibration / test windows: "+prob.windows.train+" / "+prob.windows.calibration+" / "+prob.windows.test+". Test whole-path coverage: "+fmt(prob.calibration.test_full_path_coverage*100,2)+"% (nominal 90%). "+fmt(prob.risk.runs)+" conditional Monte Carlo runs; "+prob.risk.observed_events+" observed proximity events."));
 table("probtest",["Horizon (s)","Learned mean ADE (m)","CV ADE (m)","Learned mean FDE (m)","CV FDE (m)"],prob.test.map(r=>[r.horizon_s,r.learned_mean_ade_m,r.cv_ade_m,r.learned_mean_fde_m,r.cv_fde_m]));
 $("externalrisk").append(node("p",fmt(external.total_mc_draws)+" conditional draws across "+external.eligible_pair_windows+" eligible windows."));
 table("externalrisk_table",["Radius (m)","Observed positive","Observed negative","Probabilistic Brier","CV Brier","Sensitivity at 0.5","Specificity at 0.5"],external.summary.map(r=>[r.radius_m,r.observed_positive,r.observed_negative,r.probabilistic_brier,r.deterministic_cv_brier,r.sensitivity_at_half,r.specificity_at_half]));
 table("mc",["Model","Runs","Proximity events","Conditional event fraction"],["human","braking_baseline"].map(k=>[k,mc.monte_carlo[k].runs,mc.monte_carlo[k].events,fmt(100*mc.monte_carlo[k].conditional_event_fraction,2)+"%"]));
 $("feedback_summary").textContent=fmt(feedback.cases)+" paired initial states; "+fmt(feedback.results.length)+" esmini runs.";
 table("feedback_table",["Policy","Cases","Initially inside","Proximity events","New entries","Braking steps","Mean minimum separation (m)"],feedback.summary.map(r=>[r.policy,r.cases,r.initially_inside,r.proximity_events,r.new_entries,r.total_braking_steps,r.mean_min_distance_m]));
 table("site_generalization",["Source site","Target site","Horizon (s)","CV macro ADE (m)","Learned macro ADE (m)","Delta (m)"],sitegen.directions.flatMap(d=>d.metrics.map(r=>[d.source,d.target,r.horizon_s,r.cv_macro_ade_m,r.learned_macro_ade_m,r.paired_macro_ade_delta_m])));
 $("expanded_feedback_summary").textContent=fmt(expanded.cases)+" paired states; "+fmt(expanded.cases*4)+" simulator runs.";
 table("expanded_feedback_table",["Policy","Initially outside","New entries","Mean min distance (m)","Mean final speed (m/s)"],expanded.summary.by_policy.map(r=>[r.policy,r.outside_at_origin,r.new_entries,r.mean_min_distance_m,r.mean_final_speed_mps]));
 table("expanded_feedback_pairs",["Policy","Reference","Entries avoided","Entries introduced","Mean distance delta (m)"],expanded.summary.paired_comparisons.map(r=>[r.policy,r.reference,r.new_entries_avoided,r.new_entries_introduced,r.mean_min_distance_delta_m]));
 $("lane_audit").textContent=fmt(lane.matched_single_road_tracks)+" matched of "+fmt(lane.total_car_trajectory_instances)+" encountered car trajectory instances. Transfer: "+lane.lane_fraction_transfer.status+" — "+(lane.lane_fraction_transfer.reason||"");
 table("lane_table",["Site","Scenario","Road","Vertices","Driving center vertices","Lane IDs","Single driving lane"],lane.matched_tracks.map(r=>[r.site,r.scenario,r.road_id,r.vertices,r.driving_center_vertices,r.lane_ids.join(", "),r.single_driving_lane]));
 table("scenario",["Variant","Vehicle speed (m/s)","Predicted min separation (m)","TTC proxy (s)"],scenario.results.map(r=>[r.label,r.vehicle_speed_mps,r.minimum_predicted_center_separation_m,r.disc_entry_ttc_s]));
 for(const n of names){const li=node("li"),a=node("a",n+".json");a.href="../reports/"+n+".json";li.append(a);$("sources").append(li)}
 $("status").textContent="Loaded "+names.length+" committed experiment reports.";
}
main().catch(e=>{$("status").textContent="Unable to load reports: "+e.message+". Serve the repository root over HTTP; no placeholder metrics shown."});