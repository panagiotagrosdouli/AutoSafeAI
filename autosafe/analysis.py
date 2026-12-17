"""Empirical statistics, cross-site transfer and a VRU constant-velocity baseline."""
import numpy as np
import pandas as pd

VRU = {"pedestrian","bicycle","cyclist"}
VEH = {"car","truck_bus","truck","bus","van"}

def describe(d):
    d=d.assign(speed=np.hypot(d.vx,d.vy))
    result=d.groupby(["site","kind"]).agg(rows=("speed","size"), mean_speed_mps=("speed","mean"),
        median_speed_mps=("speed","median"), p95_speed_mps=("speed",lambda s:s.quantile(.95))).reset_index()
    return result.to_dict("records")

def transfer_speed(d, source, target, kind, value):
    """Empirical quantile mapping between distinct sites, not a road geometry mapping."""
    if source == target:
        raise ValueError("Require two distinct recording locations, not two clips")
    speeds=np.hypot(d.vx,d.vy)
    a=np.sort(speeds[(d.site==source)&(d.kind==kind)])
    b=np.sort(speeds[(d.site==target)&(d.kind==kind)])
    if len(a)<20 or len(b)<20:
        raise ValueError("Insufficient measured samples in source or target site")
    if not np.isfinite(value) or not a[0]<=value<=a[-1]:
        raise ValueError("Source speed outside observed support")
    q=(np.searchsorted(a,value,side="left")+np.searchsorted(a,value,side="right"))/(2*len(a))
    return {"source_site":source,"target_site":target,"class":kind,"source_speed_mps":float(value),
            "quantile":float(q),"target_speed_mps":float(np.quantile(b,q)),
            "status":"marginal speed transfer only; route and lane geometry not validated"}

def vru_baseline(d,horizon=1.0):
    """Disjoint observations approximately horizon seconds apart; no fitted parameters."""
    errors=[]
    for _,g in d[d.kind.isin(VRU)].groupby(["recording","agent"]):
        g=g.sort_values("t")
        t=g.t.to_numpy(); xy=g[["x","y"]].to_numpy(); v=g[["vx","vy"]].to_numpy()
        if len(t)<3: continue
        dt=np.median(np.diff(t))
        if dt<=0: continue
        for i in range(0,len(t),max(1,int(round(horizon/dt)))):
            j=np.searchsorted(t,t[i]+horizon)
            if j<len(t) and abs(t[j]-t[i]-horizon)<=1.1*dt:
                errors.append(float(np.linalg.norm(xy[i]+v[i]*(t[j]-t[i])-xy[j])))
    if not errors: raise ValueError("No complete VRU prediction windows")
    return {"model":"constant velocity","horizon_s":horizon,"n_windows":len(errors),
            "mean_endpoint_error_m":float(np.mean(errors)),"median_endpoint_error_m":float(np.median(errors))}
