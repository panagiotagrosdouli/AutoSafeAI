"""Experimental mapless feedback controller using real esmini states and measured pedestrian replay.
The external controller integrates a point vehicle; esmini is not providing vehicle physics here.
No collision, legal compliance, or production safety claim.
"""
import ctypes as C
import math
import hashlib
from pathlib import Path
import numpy as np
import torch
from lxml import etree as E
from autosafe.openx import validate_xosc
from experiments.neural_vru import FPS,STEP,H,predict

DT=STEP/FPS
RADIUS=3.
PROB_THRESHOLD=.2
DECEL=3.

# Layout from esmini v3.12.2 esminiLib.hpp, verified against upstream example.
class State(C.Structure):
    _fields_=[("id",C.c_int),("model_id",C.c_int),("ctrl_type",C.c_int),
        *[(k,C.c_double) for k in ("timestamp","x","y","z","h","p","r")],
        ("roadId",C.c_int),("junctionId",C.c_int),("t",C.c_double),("laneId",C.c_int),
        *[(k,C.c_double) for k in ("laneOffset","s","speed","centerOffsetX","centerOffsetY","centerOffsetZ","width","length","height")],
        ("objectType",C.c_int),("objectCategory",C.c_int),("wheelAngle",C.c_double),("wheelRot",C.c_double),("visibilityMask",C.c_int)]

class Engine:
    def __init__(self,library):
        self.lib=C.CDLL(str(Path(library).resolve()))
        for name,args,result in [
          ("SE_Init",[C.c_char_p,C.c_int,C.c_int,C.c_int,C.c_int],C.c_int),
          ("SE_Close",[],None),("SE_GetIdByName",[C.c_char_p],C.c_int),
          ("SE_GetObjectState",[C.c_int,C.POINTER(State)],C.c_int),
          ("SE_ReportObjectPosXYH",[C.c_int,C.c_double,C.c_double,C.c_double],C.c_int),
          ("SE_ReportObjectSpeed",[C.c_int,C.c_double],C.c_int),
          ("SE_StepDT",[C.c_double],C.c_int),("SE_GetSimulationTime",[],C.c_double)]:
            f=getattr(self.lib,name);f.argtypes=args;f.restype=result
    def check(self,value,message):
        if value!=0:raise RuntimeError(f"{message}: esmini status {value}")
    def read(self,aid):
        state=State();self.check(self.lib.SE_GetObjectState(aid,C.byref(state)),"read state")
        xy=np.array([state.x,state.y]);speed=float(state.speed)
        if not np.isfinite([*xy,speed,state.h]).all():raise ValueError("Nonfinite engine state")
        return xy,speed,state.h
    def write(self,aid,xy,speed,h):
        self.check(self.lib.SE_ReportObjectPosXYH(aid,float(xy[0]),float(xy[1]),float(h)),"report position")
        self.check(self.lib.SE_ReportObjectSpeed(aid,float(speed)),"report speed")

def child(parent,tag,**attrs):
    return E.SubElement(parent,tag,{k:str(v) for k,v in attrs.items()})

def pos(p,xy,h):
    child(child(p,"Position"),"WorldPosition",x=float(xy[0]),y=float(xy[1]),z=0,h=float(h),p=0,r=0)

def trigger(p,tag,t):
    condition=child(child(child(p,tag),"ConditionGroup"),"Condition",name=tag+str(t),delay=0,conditionEdge="none")
    child(child(condition,"ByValueCondition"),"SimulationTimeCondition",value=t,rule="greaterThan")

def scenario(path,ego,ped,h):
    root=E.Element("OpenSCENARIO")
    child(root,"FileHeader",revMajor=1,revMinor=0,date="2026-12-17T00:00:00",description="Mapless external point dynamics test; not recorded geometry",author="AutoSafeAI")
    child(root,"ParameterDeclarations");child(root,"CatalogLocations");child(root,"RoadNetwork")
    ent=child(root,"Entities")
    for name in ["Ego","VRU"]:
        obj=child(ent,"ScenarioObject",name=name)
        if name=="Ego":
            body=child(obj,"Vehicle",name="GenericCar",vehicleCategory="car")
            box=child(body,"BoundingBox");child(box,"Center",x=0,y=0,z=.75);child(box,"Dimensions",width=1.8,length=4.5,height=1.5)
            child(body,"Performance",maxSpeed=40,maxAcceleration=3,maxDeceleration=8)
            ax=child(body,"Axles")
            for tag,x in [("FrontAxle",1.3),("RearAxle",-1.3)]:
                child(ax,tag,maxSteering=.5 if tag=="FrontAxle" else 0,wheelDiameter=.6,trackWidth=1.6,positionX=x,positionZ=.3)
        else:
            body=child(obj,"Pedestrian",name="GenericPedestrian",mass=75,model="",pedestrianCategory="pedestrian")
            box=child(body,"BoundingBox");child(box,"Center",x=0,y=0,z=.85);child(box,"Dimensions",width=.5,length=.5,height=1.7)
        child(body,"Properties")
        controller=child(child(obj,"ObjectController"),"Controller",name="External_"+name)
        props=child(controller,"Properties")
        for k,v in [("esminiController","ExternalController"),("mode","override"),("useGhost","false")]:
            child(props,"Property",name=k,value=v)
    sb=child(root,"Storyboard")
    actions=child(child(sb,"Init"),"Actions")
    for name,xy,heading in [("Ego",ego,h),("VRU",ped,0)]:
        private=child(actions,"Private",entityRef=name)
        pos(child(child(private,"PrivateAction"),"TeleportAction"),xy,heading)
        child(child(private,"PrivateAction"),"ActivateControllerAction",longitudinal="true",lateral="true")
    act=child(child(sb,"Story",name="ExternalControl"),"Act",name="ControlAct")
    mg=child(act,"ManeuverGroup",name="NeverTriggered",maximumExecutionCount=1)
    child(child(mg,"Actors",selectTriggeringEntities="false"),"EntityRef",entityRef="Ego")
    event=child(child(mg,"Maneuver",name="Placeholder"),"Event",name="AfterExperiment",priority="overwrite")
    pos(child(child(child(event,"Action",name="Noop"),"PrivateAction"),"TeleportAction"),ego,h)
    trigger(event,"StartTrigger",100);trigger(act,"StartTrigger",0);trigger(sb,"StopTrigger",10)
    path.parent.mkdir(parents=True,exist_ok=True)
    E.ElementTree(root).write(str(path),xml_declaration=True,encoding="UTF-8",pretty_print=True)

def forecast(history,models,scale):
    past=np.asarray(history)-history[-1]
    v=-past[0]/(6*DT)
    speed=np.linalg.norm(v);c,s=v/speed if speed>1e-6 else (1.,0.)
    R=np.array([[c,-s],[s,c]])
    cv=np.arange(1,H+1)[:,None]*DT*(v@R)
    if models:
        x=torch.tensor((past@R)[None]/scale,dtype=torch.float32)
        with torch.no_grad():
            residual=np.mean([m(x).numpy()[0] for m in models],axis=0)*scale
        cv=cv+residual
    return cv,R

def one(engine,path,state,te,models,bank,scale,policy):
    i=state["i"];origin=state["origin"];R=state["R"];ego0=state["vehicle_origin"];heading=state["vehicle_heading"]
    direction=np.array([math.cos(heading),math.sin(heading)])
    observed=te["y"][i]@R.T+origin
    past=list(te["x"][i]@R.T+origin)
    rng=np.random.default_rng(42)
    lib=engine.lib;engine.check(lib.SE_Init(str(path.resolve()).encode(),0,0,0,0),"init")
    try:
        ego=lib.SE_GetIdByName(b"Ego");ped=lib.SE_GetIdByName(b"VRU")
        if min(ego,ped)<0:raise RuntimeError("Missing simulator entity")
        speed=max(0.,state["vehicle_speed"])
        engine.write(ego,ego0,speed,heading);engine.write(ped,origin,0.,0.)
        min_dist=float(np.linalg.norm(ego0-origin));initial_distance=min_dist
        brakes=0;maximum_tracking_error=0.;peak_probability=0.;inside_steps=0;distance_travelled=0.
        for k,target in enumerate(observed):
            ep,actual_speed,_=engine.read(ego);pp,_,_=engine.read(ped)
            # Sensor state is supplied by esmini, not a future pedestrian label.
            if np.linalg.norm(pp-past[-1])>.10:raise RuntimeError("Pedestrian state differs from replay history")
            if abs(actual_speed-speed)>.15:raise RuntimeError("Ego speed command not retained")
            probability=0.
            if policy!="coast":
                mean,rot=forecast(past[-7:],models,scale)
                ix=rng.integers(len(bank),size=128)
                candidates=(mean[None]+bank[ix])@rot.T+pp
                prospective=ep+np.arange(1,H+1)[:,None]*DT*actual_speed*direction
                minimum=np.linalg.norm(candidates-prospective[None],axis=-1).min(axis=1)
                probability=float(np.mean(minimum<=RADIUS))
            braking=policy!="coast" and probability>=PROB_THRESHOLD
            peak_probability=max(peak_probability,probability)
            brakes+=int(braking and actual_speed>1e-8)
            speed=max(0.,actual_speed-DECEL*DT) if braking else max(0.,actual_speed)
            next_ego=ep+(actual_speed+speed)*.5*DT*direction
            dp=target-pp;ped_speed=float(np.linalg.norm(dp)/DT)
            ped_heading=math.atan2(dp[1],dp[0]) if ped_speed>1e-8 else 0.
            # External point dynamics, followed by a genuine engine step and state readback.
            engine.write(ego,next_ego,speed,heading);engine.write(ped,target,ped_speed,ped_heading)
            engine.check(lib.SE_StepDT(DT),"step")
            e,_,_=engine.read(ego);p,_,_=engine.read(ped)
            error=max(float(np.linalg.norm(e-next_ego)),float(np.linalg.norm(p-target)))
            maximum_tracking_error=max(maximum_tracking_error,error)
            if error>.10:raise RuntimeError(f"Simulator rejected commanded position: {error}")
            past.append(p)
            separation=float(np.linalg.norm(e-p))
            min_dist=min(min_dist,separation);inside_steps+=int(separation<=RADIUS)
            distance_travelled+=float(np.linalg.norm(e-ep))
        elapsed=lib.SE_GetSimulationTime()
        if abs(elapsed-H*DT)>.1:raise RuntimeError("Unexpected simulation duration")
        return {"policy":policy,"steps":H,"simulated_s":elapsed,"min_center_distance_m":min_dist,
                "proximity_at_3m":min_dist<=RADIUS,"braking_steps":brakes,"peak_forecast_probability":peak_probability,
                "final_speed_mps":speed,"max_command_readback_error_m":maximum_tracking_error,
                "initially_inside":initial_distance<=RADIUS,"new_entry":initial_distance>RADIUS and min_dist<=RADIUS,
                "inside_sampled_duration_s":inside_steps*DT,"distance_travelled_m":distance_travelled}
    finally:lib.SE_Close()

def summarize(results):
    """Paired descriptive metrics, with all eligible cases and pre-entry subset."""
    labels=["coast","CV","LSTM","Transformer"]
    by_id={}
    for row in results:
        case=by_id.setdefault(row["case_index"],{})
        if row["policy"] in case:raise ValueError("Duplicate policy")
        case[row["policy"]]=row
    if any(set(case)!=set(labels) for case in by_id.values()):
        raise ValueError("Incomplete paired cases")
    def mean(a):return float(np.mean(a)) if len(a) else None
    summary=[]
    for label in labels:
        rows=[c[label] for c in by_id.values()]
        outside=[r for r in rows if not r["initially_inside"]]
        summary.append({"policy":label,"cases":len(rows),"initially_inside":len(rows)-len(outside),
            "all_proximity_events":sum(r["proximity_at_3m"] for r in rows),
            "outside_at_origin":len(outside),"new_entries":sum(r["new_entry"] for r in outside),
            "new_entry_fraction":mean([r["new_entry"] for r in outside]),
            "mean_min_distance_m":mean([r["min_center_distance_m"] for r in rows]),
            "mean_inside_sampled_duration_s":mean([r["inside_sampled_duration_s"] for r in rows]),
            "mean_distance_travelled_m":mean([r["distance_travelled_m"] for r in rows]),
            "mean_final_speed_mps":mean([r["final_speed_mps"] for r in rows]),
            "cases_with_effective_braking":sum(r["braking_steps"]>0 for r in rows)})
    comparisons=[]
    for label,reference in [("CV","coast"),("LSTM","coast"),("Transformer","coast"),("LSTM","CV"),("Transformer","CV")]:
        pairs=[(c[label],c[reference]) for c in by_id.values()]
        outside=[(a,b) for a,b in pairs if not a["initially_inside"]]
        clips=sorted({a["clip"] for a,b in pairs})
        # Differences are clustered by clip and reported, not treated as IID cases.
        differences=[{"clip":clip,"cases":sum(a["clip"]==clip for a,b in pairs),
          "mean_min_distance_delta_m":mean([a["min_center_distance_m"]-b["min_center_distance_m"] for a,b in pairs if a["clip"]==clip]),
          "mean_inside_duration_delta_s":mean([a["inside_sampled_duration_s"]-b["inside_sampled_duration_s"] for a,b in pairs if a["clip"]==clip])} for clip in clips]
        comparisons.append({"policy":label,"reference":reference,
          "paired_cases":len(pairs),"outside_at_origin":len(outside),
          "new_entries_avoided":sum(b["new_entry"] and not a["new_entry"] for a,b in outside),
          "new_entries_introduced":sum(a["new_entry"] and not b["new_entry"] for a,b in outside),
          "mean_min_distance_delta_m":mean([a["min_center_distance_m"]-b["min_center_distance_m"] for a,b in pairs]),
          "mean_inside_duration_delta_s":mean([a["inside_sampled_duration_s"]-b["inside_sampled_duration_s"] for a,b in pairs]),
          "mean_distance_travelled_delta_m":mean([a["distance_travelled_m"]-b["distance_travelled_m"] for a,b in pairs]),
          "clip_macro_min_distance_delta_m":mean([r["mean_min_distance_delta_m"] for r in differences]),
          "by_clip":differences})
    return {"by_policy":summary,"paired_comparisons":comparisons,
       "inference":"Descriptive within-state contrasts and clip means. Only four reused recording clips from two sites; no credible independent-cluster significance test or population inference."}

def run_feedback(library,schema,out,states,te,ensembles,banks,scale,*,all_cases=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    engine=Engine(library);results=[]
    eligible=[s for s in states if s["vehicle_speed"]>=.5]
    if all_cases:
        selected=sorted(eligible,key=lambda s:(s["clip"],s["i"]))
    else:
        selected=[min([s for s in eligible if s["clip"]==clip],key=lambda s:(s["initial"],s["i"])) for clip in sorted({s["clip"] for s in eligible})]
    for state in selected:
        clip=state["clip"]
        path=out/(clip+"_"+str(state["i"])+".xosc")
        scenario(path,state["vehicle_origin"],state["origin"],state["vehicle_heading"])
        validation=validate_xosc(path,schema)
        if not validation["schema_valid"]:raise ValueError(str(validation["errors"]))
        for policy in ["coast","CV","LSTM","Transformer"]:
            result=one(engine,path,state,te,ensembles.get(policy,[]),banks.get(policy,banks["CV"]),scale,policy)
            result.update(case_index=state["i"],clip=clip,frame=state["frame"],initial_distance_m=state["initial"],scenario_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            results.append(result)
    if not results:raise ValueError("No eligible feedback cases")
    return {"results":results,"cases":len(results)//4,"selection":"all eligible moving vehicle states" if all_cases else "one state per clip with smallest initial separation",
      "exclusions":{"vehicle_speed_below_0_5_mps":len(states)-len(eligible)},
      "summary":summarize(results),"engine_sha256":hashlib.sha256(Path(library).read_bytes()).hexdigest(),
      "parameters":{"dt_s":DT,"radius_m":RADIUS,"probability_threshold":PROB_THRESHOLD,"deceleration_mps2":DECEL,"draws_per_control_step":128},
      "scope":"Real esmini API feedback and externally integrated point dynamics. Pedestrian replay is fixed observed future; vehicle response is counterfactual. No road map, physical footprint, reactive pedestrian, production controller, or legal compliance. Sampled duration is a discrete right-endpoint approximation."}
