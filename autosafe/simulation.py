"""Data-calibrated planar interaction model; NOT a validated AV safety system."""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from scipy.stats import binomtest
from .analysis import VRU, VEH

def pairs(d):
    """At roughly 1 Hz extract the closest simultaneously observed VRU per vehicle."""
    records=[]
    for rec,rd in d.groupby("recording"):
        rd=rd.copy()
        dt=rd[["frame","t"]].drop_duplicates().sort_values("frame").t.diff().median()
        if not np.isfinite(dt) or dt<=0: continue
        veh=rd[rd.kind.isin(VEH)].copy()
        veh["speed"]=np.hypot(veh.vx,veh.vy)
        vru=rd[rd.kind.isin(VRU)]
        for _,g in veh.groupby("agent"):
            g=g.sort_values("t")
            g["accel"]=g.speed.diff()/g.t.diff()
            g.loc[g.t.diff()>1.5*dt,"accel"]=np.nan
            for row in g.iloc[::max(1,round(1/dt))].itertuples():
                others=vru[vru.frame==row.frame]
                if others.empty or not np.isfinite(row.accel): continue
                ds=np.hypot(others.x-row.x,others.y-row.y)
                p=others.loc[ds.idxmin()]
                records.append(dict(recording=rec,site=row.site,agent=row.agent,frame=int(row.frame),
                    gap=float(ds.min()),speed=row.speed,accel=row.accel,
                    x=row.x,y=row.y,vx=row.vx,vy=row.vy,px=p.x,py=p.y,pvx=p.vx,pvy=p.vy,
                    vru_kind=p.kind))
    if not records: raise ValueError("No synchronized vehicle-VRU pairs with acceleration")
    return pd.DataFrame(records)

def fit_driver(train):
    if len(train)<10: raise ValueError("Too few calibration pairs")
    x=train[["gap","speed"]].to_numpy()
    a=train.accel.to_numpy()
    model=Ridge(alpha=1.0).fit(x,a)
    residual=a-model.predict(x)
    return model,residual,(float(a.min()),float(a.max()))

def simulate(start,model,residual,bounds,rng,horizon=4.0,dt=.1,threshold=2.0,mode="human"):
    """2D center-distance surrogate, no footprint or map; fixed-heading vehicle and CV VRU."""
    v=np.array([start.x,start.y],float); p=np.array([start.px,start.py],float)
    speed=float(start.speed)
    direction=np.array([start.vx,start.vy])/max(speed,1e-8)
    pv=np.array([start.pvx,start.pvy],float)
    noise=float(rng.choice(residual))
    distances=[float(np.linalg.norm(p-v))]
    for _ in range(round(horizon/dt)):
        gap=distances[-1]
        a=float(model.predict([[gap,speed]])[0]+noise)
        if mode=="braking_baseline" and gap<6:
            a=min(a,-3.0) # explicitly assumed comparator, not measured AV controller
        elif mode!="braking_baseline" and mode!="human":
            raise ValueError("Unknown driver mode")
        a=np.clip(a,bounds[0],bounds[1]) if mode=="human" else np.clip(a,min(bounds[0],-3),bounds[1])
        speed=max(0.,speed+a*dt)
        v+=direction*speed*dt; p+=pv*dt
        distances.append(float(np.linalg.norm(p-v)))
    return min(distances), min(distances)<=threshold

def monte_carlo(train,test,n=1000,seed=42,threshold=2.0):
    if n<=0 or threshold<=0: raise ValueError("n and threshold must be positive")
    if set(train.recording)&set(test.recording): raise ValueError("Recording leakage")
    if test.empty: raise ValueError("No holdout scenarios")
    model,residual,bounds=fit_driver(train)
    mae=float(np.mean(np.abs(test.accel-model.predict(test[["gap","speed"]].to_numpy()))))
    result={"kind":"simulation, not measured crashes","n":n,"seed":seed,"center_distance_threshold_m":threshold,
            "holdout_accel_mae_mps2":mae,"train_pairs":len(train),"test_pairs":len(test),
            "driver_coefficients":model.coef_.tolist(),"modes":{}}
    for mode in ("human","braking_baseline"):
        rng=np.random.default_rng(seed)
        sims=[simulate(test.iloc[rng.integers(len(test))],model,residual,bounds,rng,threshold=threshold,mode=mode)
              for _ in range(n)]
        count=sum(int(hit) for _,hit in sims)
        ci=binomtest(count,n).proportion_ci(confidence_level=.95,method="wilson")
        result["modes"][mode]={"center_distance_events":count,"conditional_event_fraction":count/n,
            "simulation_only_wilson_95":[float(ci.low),float(ci.high)],
            "mean_min_center_distance_m":float(np.mean([d for d,_ in sims]))}
    return result
