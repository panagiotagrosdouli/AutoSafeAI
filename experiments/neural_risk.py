"""Neural ensemble forecasts + held-out residual bootstrap + observed proximity labels."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import requests
import torch
from experiments.neural_vru import (BASE,SOURCE,FPS,STEP,FUTURE,H,SEEDS,SPLIT,build,metrics,
    train_one,predict,ResidualLSTM,ResidualTransformer)
CAL=["intersection_05","roundabout_04"]
SPLITS={"train":[c for c in SPLIT["train"] if c not in CAL],
        "validation":SPLIT["validation"],"calibration":CAL,"test":SPLIT["test"]}
RADII=[2.,3.,4.]
DRAWS=1000

def vehicles(root,clips):
    out={};manifest=[]
    for clip in clips:
        path=root/f"{clip}_traj_veh_filtered.csv"
        if not path.exists():
            r=requests.get(BASE+path.name,timeout=(20,120));r.raise_for_status();path.write_bytes(r.content)
        data=path.read_bytes()
        d=pd.read_csv(path,usecols=["id","frame","x_est","y_est","psi_est","vel_est"])
        if d.empty or d.duplicated(["id","frame"]).any() or not np.isfinite(d[["frame","x_est","y_est","psi_est","vel_est"]]).all().all():
            raise ValueError(f"Bad vehicle data {clip}")
        agents={}
        for aid,g in d.groupby("id"):
            agents[str(aid)]={int(row.frame):np.array([row.x_est,row.y_est,row.psi_est,row.vel_est]) for row in g.itertuples()}
        out[clip]=agents
        manifest.append({"clip":clip,"url":BASE+path.name,"sha256":hashlib.sha256(data).hexdigest(),"rows":len(d)})
    return out,manifest

def interactions(te,veh):
    states=[];exclusions={"no_vehicle_at_origin":0,"nearest_vehicle_missing_future":0}
    steps=np.arange(STEP,FUTURE+1,STEP)
    for i,(clip,frame,p,R) in enumerate(zip(te["clips"],te["origin_frames"],te["origins"],te["rotations"])):
        available=[(aid,rows,rows[int(frame)]) for aid,rows in veh[clip].items() if int(frame) in rows]
        if not available:
            exclusions["no_vehicle_at_origin"]+=1;continue
        aid,rows,a=min(available,key=lambda o:np.linalg.norm(o[2][:2]-p))
        if any(int(frame+j) not in rows for j in steps):
            exclusions["nearest_vehicle_missing_future"]+=1;continue
        obs=np.stack([rows[int(frame+j)][:2] for j in steps])
        v=a[3]*np.array([np.cos(a[2]),np.sin(a[2])])
        cv=a[:2]+steps[:,None]/FPS*v
        ptrue=te["y"][i]@R.T+p
        initial=float(np.linalg.norm(a[:2]-p))
        label=min(initial,float(np.linalg.norm(obs-ptrue,axis=-1).min()))
        states.append({"i":i,"clip":str(clip),"frame":int(frame),"origin":p,"R":R,"vehicle":cv,"vehicle_origin":a[:2],"vehicle_heading":float(a[2]),"vehicle_speed":float(a[3]),"initial":initial,"observed_min":label})
    if not states:raise ValueError("No complete vehicle interactions")
    return states,exclusions

def risk_metrics(pred,bank,states):
    rng=np.random.default_rng(42)
    labels=[];probs=[]
    for s in states:
        # Whole calibrated residual paths preserve temporal dependence.
        ix=rng.integers(len(bank),size=DRAWS)
        paths=(pred[s["i"]][None,:,:]+bank[ix])@s["R"].T+s["origin"]
        mins=np.minimum(s["initial"],np.linalg.norm(paths-s["vehicle"][None,:,:],axis=-1).min(axis=1))
        labels.append([s["observed_min"]<=r for r in RADII])
        probs.append([(mins<=r).mean() for r in RADII])
    y=np.asarray(labels,dtype=float);p=np.asarray(probs)
    return [{"radius_m":r,"pairs":len(y),"observed_positive":int(y[:,i].sum()),
             "brier":float(np.mean((p[:,i]-y[:,i])**2)),
             "mean_forecast_probability":float(p[:,i].mean()),
             "sensitivity_at_half":float(np.mean(p[y[:,i]==1,i]>=.5)) if y[:,i].sum() else None,
             "specificity_at_half":float(np.mean(p[y[:,i]==0,i]<.5)) if (y[:,i]==0).any() else None}
            for i,r in enumerate(RADII)]

def tube(cal,calpred,test,testpred):
    score=np.linalg.norm(cal["y"]-calpred,axis=-1).max(axis=1)
    groups=cal["groups"];values=np.sort([score[groups==g].max() for g in set(groups)])
    rank=int(np.ceil(.9*(len(values)+1)))
    radius=float(values[rank-1]) if rank<=len(values) else None
    err=np.linalg.norm(test["y"]-testpred,axis=-1).max(axis=1)
    return {"calibration_tracks":len(values),"nominal":.9,"radius_m":radius,
            "test_window_coverage":float(np.mean(err<=radius)) if radius is not None else None,
            "test_track_coverage":float(np.mean([err[test["groups"]==g].max()<=radius for g in set(test["groups"])])) if radius is not None else None}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=Path("data/neural_dut"))
    parser.add_argument("--out",type=Path,default=Path("runs/neural_risk/report.json"))
    parser.add_argument("--esmini-lib",type=Path)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--all-feedback-cases",action="store_true")
    args=parser.parse_args();args.data.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(2);torch.use_deterministic_algorithms(True)
    assert len(set(sum(SPLITS.values(),[])))==sum(map(len,SPLITS.values()))
    ds={k:build(args.data,v) for k,v in SPLITS.items()}
    tr,va,cal,te=(ds[k] for k in ("train","validation","calibration","test"))
    scale=max(float(np.sqrt(np.mean(tr["x"]**2))),.1)
    veh,manifest=vehicles(args.data,SPLITS["test"])
    states,exclusions=interactions(te,veh)
    models=[];ensembles={};banks={}
    for label,cls in [("CV",None),("LSTM",ResidualLSTM),("Transformer",ResidualTransformer)]:
        cp=[];tp=[];training=[];members=[]
        if cls is None:cp=[cal["cv"]];tp=[te["cv"]]
        else:
            for seed in SEEDS:
                model,epoch,loss=train_one(cls,seed,tr,va,te,scale,25,return_model=True)
                members.append(model)
                cp.append(predict(model,cal,scale));tp.append(predict(model,te,scale))
                training.append({"seed":seed,"best_epoch":epoch,"validation_3s_macro_ade_m":loss})
        calpred=np.mean(cp,axis=0);testpred=np.mean(tp,axis=0)
        bank=cal["y"]-calpred
        ensembles[label]=members;banks[label]=bank
        models.append({"model":label,"training":training,"forecast":metrics(te,testpred),
                       "calibration":tube(cal,calpred,te,testpred),
                       "risk":risk_metrics(testpred,bank,states)})
    result={"source_commit":SOURCE,"split":SPLITS,"windows":{k:len(v["x"]) for k,v in ds.items()},
        "source_manifest":[m for d in ds.values() for m in d["manifest"]]+manifest,
        "eligible_interactions":len(states),"exclusions":exclusions,"draws_per_interaction_per_model":DRAWS,
        "total_draws":len(states)*DRAWS*len(models),"models":models,
        "method":"Three-seed neural ensemble means with separate calibration residual path bootstrap. Nearest vehicle selected at origin before future completeness gate; CV vehicle forecast. Discrete 6 Hz center-distance event within 3 s, compared to observed centers at identical frames, including origin. Common test states, same RNG across model families.",
        "limitations":"Previously examined test clips, not independent site validation. Filtered trajectories may have upstream smoothing. Residual exchangeability and calibration guarantee unproven; CV vehicle uncertainty omitted. Center separation is not collision risk. No closed-loop esmini evaluation in this experiment."}
    if args.esmini_lib:
        if args.schema is None:raise ValueError("Schema required for feedback test")
        from experiments.esmini_feedback import run_feedback
        result["feedback"]=run_feedback(args.esmini_lib,args.schema,args.out.parent/"scenarios",states,te,ensembles,banks,scale,all_cases=args.all_feedback_cases)
        report={k:v for k,v in result["feedback"].items() if k!="results"}
        print(json.dumps({"feedback_summary":report}),flush=True)
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ["windows","eligible_interactions","exclusions","total_draws","models"]}),flush=True)
if __name__=="__main__":main()
