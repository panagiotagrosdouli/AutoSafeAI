"""Train compact LSTM/Transformer residual forecasts on real DUT pedestrian clips.
Only aggregate evidence is exported; raw data and weights remain local.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path
import copy
import numpy as np
import pandas as pd
import requests
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

SOURCE="80b8c746833664cd1e5244fccad79c7f2a7cbe31"
BASE=f"https://raw.githubusercontent.com/dongfang-steven-yang/vci-dataset-dut/{SOURCE}/data/trajectories_filtered/"
FPS=23.98
STEP=4
HISTORY=24
FUTURE=72
H=FUTURE//STEP
SPLIT={
 "train":[f"intersection_{i:02d}" for i in [3,4,5,6,7,8,9,10,11,13,14,15]]+[f"roundabout_{i:02d}" for i in [1,2,3,4,5,6,7,9,11]],
 "validation":["intersection_01","intersection_02","roundabout_08"],
 "test":["intersection_12","intersection_16","intersection_17","roundabout_10"],
}
SEEDS=[42,43,44]

def fetch(root,clip):
    p=root/f"{clip}_traj_ped_filtered.csv"
    url=BASE+p.name
    if not p.exists():
        r=requests.get(url,timeout=(20,120))
        r.raise_for_status()
        p.write_bytes(r.content)
    data=p.read_bytes()
    if not data.startswith(b"id,frame,label,"):
        raise ValueError(f"Unexpected source header {p}")
    return p,{"clip":clip,"url":url,"sha256":hashlib.sha256(data).hexdigest(),"git_blob_sha1":hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()}

def build(root,clips):
    x,y,cv,groups,sites,manifest,origins,rotations,origin_frames,clips_out=[],[],[],[],[],[],[],[],[],[]
    for clip in clips:
        p,m=fetch(root,clip)
        d=pd.read_csv(p,usecols=["id","frame","x_est","y_est"])
        if d.empty or d.duplicated(["id","frame"]).any() or not np.isfinite(d[["frame","x_est","y_est"]]).all().all():
            raise ValueError(f"Invalid source {clip}")
        start=len(x)
        for aid,g in d.groupby("id",sort=True):
            g=g.sort_values("frame")
            frames=g.frame.to_numpy(dtype=np.int64)
            xy=g[["x_est","y_est"]].to_numpy(dtype=np.float64)
            # Do not bridge gaps; require continuous frames and nonoverlapping future windows.
            cuts=np.r_[0,np.flatnonzero(np.diff(frames)!=1)+1,len(frames)]
            for a,b in zip(cuts[:-1],cuts[1:]):
                for i in range(a+HISTORY,b-FUTURE,FUTURE):
                    past=xy[i-HISTORY:i+1:STEP]-xy[i]
                    future=xy[i+STEP:i+FUTURE+1:STEP]-xy[i]
                    v=-past[0]/(HISTORY/FPS)
                    speed=np.linalg.norm(v)
                    c,s=(v/speed) if speed>1e-6 else (1.,0.)
                    R=np.array([[c,-s],[s,c]])
                    past=past@R;future=future@R;v=v@R
                    base=np.arange(STEP,FUTURE+1,STEP)[:,None]/FPS*v
                    x.append(past);y.append(future);cv.append(base)
                    groups.append(f"{clip}:{aid}")
                    origins.append(xy[i].copy());rotations.append(R);origin_frames.append(frames[i]);clips_out.append(clip)
                    sites.append("crosswalk" if clip.startswith("intersection") else "shared_space")
        m.update(rows=len(d),tracks=int(d.id.nunique()),windows=len(x)-start)
        manifest.append(m)
    if not x:
        raise ValueError("No complete windows")
    return {"x":np.asarray(x,dtype=np.float32),"y":np.asarray(y,dtype=np.float32),
            "cv":np.asarray(cv,dtype=np.float32),"groups":np.array(groups),"sites":np.array(sites),"manifest":manifest,"origins":np.asarray(origins),"rotations":np.asarray(rotations),"origin_frames":np.asarray(origin_frames),"clips":np.asarray(clips_out)}

class ResidualLSTM(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder=nn.LSTM(2,64,batch_first=True)
        self.head=nn.Sequential(nn.Linear(64,64),nn.ReLU(),nn.Linear(64,H*2))
    def forward(self,x):
        z,_=self.encoder(x)
        return self.head(z[:,-1]).reshape(-1,H,2)

class ResidualTransformer(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed=nn.Linear(2,48)
        self.position=nn.Parameter(torch.zeros(1,HISTORY//STEP+1,48))
        nn.init.normal_(self.position,std=.02)
        block=nn.TransformerEncoderLayer(48,4,96,dropout=.1,batch_first=True)
        self.encoder=nn.TransformerEncoder(block,2)
        self.head=nn.Sequential(nn.Linear(48,64),nn.ReLU(),nn.Linear(64,H*2))
    def forward(self,x):
        z=self.encoder(self.embed(x)+self.position[:,:x.shape[1]])
        return self.head(z[:,-1]).reshape(-1,H,2)

def arrays(d,scale):
    return TensorDataset(torch.from_numpy(d["x"]/scale),torch.from_numpy((d["y"]-d["cv"])/scale))

def predict(model,d,scale):
    model.eval()
    with torch.no_grad():
        p=torch.cat([model(x) for (x,) in DataLoader(TensorDataset(torch.from_numpy(d["x"]/scale)),batch_size=256)])
    return p.numpy()*scale+d["cv"]

def metrics(d,pred):
    errors=np.linalg.norm(pred-d["y"],axis=-1)
    if not np.isfinite(errors).all():raise ValueError("Nonfinite prediction")
    out=[]
    for site in ["all","crosswalk","shared_space"]:
        mask=np.ones(len(errors),dtype=bool) if site=="all" else d["sites"]==site
        if not mask.any():continue
        g=d["groups"][mask]
        for h in [6,12,18]:
            ade=errors[mask,:h].mean(1);fde=errors[mask,h-1]
            out.append({"site":site,"horizon_s":h*STEP/FPS,"windows":int(mask.sum()),"tracks":len(set(g)),
                 "ade_m":float(ade.mean()),"fde_m":float(fde.mean()),
                 "track_macro_ade_m":float(np.mean([ade[g==a].mean() for a in set(g)])),
                 "track_macro_fde_m":float(np.mean([fde[g==a].mean() for a in set(g)]))})
    return out

def train_one(model_class,seed,tr,va,te,scale,epochs,*,return_model=False):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    gen=torch.Generator().manual_seed(seed)
    model=model_class()
    opt=torch.optim.AdamW(model.parameters(),lr=1e-3,weight_decay=1e-4)
    criterion=nn.SmoothL1Loss()
    loader=DataLoader(arrays(tr,scale),batch_size=128,shuffle=True,generator=gen)
    best=None;best_loss=float("inf");best_epoch=0;history=[]
    for epoch in range(1,epochs+1):
        model.train();losses=[]
        for x,y in loader:
            opt.zero_grad(set_to_none=True);loss=criterion(model(x),y)
            if not torch.isfinite(loss):raise ValueError("Nonfinite loss")
            loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            losses.append(float(loss.detach()))
        val=metrics(va,predict(model,va,scale))
        score=next(r["track_macro_ade_m"] for r in val if r["site"]=="all" and r["horizon_s"]>2.9)
        history.append({"epoch":epoch,"train_batch_mean_loss":float(np.mean(losses)),"validation_3s_macro_ade_m":score})
        if score<best_loss-1e-6:
            best_loss=score;best_epoch=epoch;best=copy.deepcopy(model.state_dict())
        if epoch-best_epoch>=5:break
    if best is None:raise ValueError("No valid checkpoint")
    model.load_state_dict(best)
    if return_model:return model,best_epoch,best_loss
    return {"model":model_class.__name__,"seed":seed,"parameters":sum(p.numel() for p in model.parameters()),
            "best_epoch":best_epoch,"validation_3s_macro_ade_m":best_loss,"history":history,
            "test":metrics(te,predict(model,te,scale))}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,default=Path("data/neural_dut"))
    p.add_argument("--out",type=Path,default=Path("runs/neural/report.json"))
    p.add_argument("--epochs",type=int,default=25)
    a=p.parse_args()
    if a.epochs<1:raise ValueError("Positive epochs required")
    torch.set_num_threads(2);torch.use_deterministic_algorithms(True)
    a.data.mkdir(parents=True,exist_ok=True)
    assert len(set(sum(SPLIT.values(),[])))==sum(map(len,SPLIT.values()))
    ds={k:build(a.data,v) for k,v in SPLIT.items()}
    tr,va,te=(ds[k] for k in ("train","validation","test"))
    scale=max(float(np.sqrt(np.mean(tr["x"]**2))),.1)
    result={"source_commit":SOURCE,"source_manifest":[m for d in ds.values() for m in d["manifest"]],
            "split":SPLIT,"windows":{k:len(d["x"]) for k,d in ds.items()},
            "tracks":{k:len(set(d["groups"])) for k,d in ds.items()},
            "torch_version":torch.__version__,"seeds":SEEDS,"input_scale_m":scale,
            "sampling_hz":FPS/STEP,"history_s":HISTORY/FPS,"max_horizon_s":FUTURE/FPS,
            "baseline":metrics(te,te["cv"]),"runs":[],
            "limitations":"Clip-disjoint, not independent geographical sites; previously examined test clips are not a fresh blind external test. Filtered positions may contain upstream temporal smoothing. Pedestrian only; deterministic residual forecasts, not probabilistic neural models. No collision or regulatory claims."}
    for model in [ResidualLSTM,ResidualTransformer]:
        for seed in SEEDS:
            run=train_one(model,seed,tr,va,te,scale,a.epochs)
            result["runs"].append(run)
            print(model.__name__,seed,"best epoch",run["best_epoch"],flush=True)
    summary=[]
    for model in [ResidualLSTM.__name__,ResidualTransformer.__name__]:
        runs=[r for r in result["runs"] if r["model"]==model]
        for i,row in enumerate(runs[0]["test"]):
            s={k:row[k] for k in ["site","horizon_s","windows","tracks"]}
            s["model"]=model
            for key in ["ade_m","fde_m","track_macro_ade_m","track_macro_fde_m"]:
                values=[r["test"][i][key] for r in runs]
                s[key+"_mean"]=float(np.mean(values));s[key+"_seed_sd"]=float(np.std(values,ddof=1))
            summary.append(s)
    result["summary"]=summary
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"windows":result["windows"],"summary":[r for r in summary if r["site"]=="all"]}),flush=True)

if __name__=="__main__":
    main()
