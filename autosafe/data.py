"""Load real observations. Never silently substitute fabricated trajectories."""
from pathlib import Path
import hashlib
import pandas as pd
import numpy as np
import requests

DUT_COMMIT = "80b8c746833664cd1e5244fccad79c7f2a7cbe31"
DUT_BASE = f"https://raw.githubusercontent.com/dongfang-steven-yang/vci-dataset-dut/{DUT_COMMIT}/data/trajectories_filtered/"
DUT_FILES = [f"intersection_{i:02d}_traj_{k}_filtered.csv" for i in (1, 2) for k in ("ped", "veh")]
COLS = ["site", "recording", "agent", "kind", "frame", "t", "x", "y", "vx", "vy"]

def fetch_dut(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    for name in DUT_FILES:
        response = requests.get(DUT_BASE + name, timeout=60)
        response.raise_for_status()
        if not response.content.startswith(b"id,frame,label,"):
            raise ValueError(f"Unexpected data format: {name}")
        (root / name).write_bytes(response.content)

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def validate(df):
    df = df[COLS].copy()
    numeric = ["frame", "t", "x", "y", "vx", "vy"]
    df[numeric] = df[numeric].apply(pd.to_numeric, errors="raise")
    if df.empty or not np.isfinite(df[numeric]).all().all():
        raise ValueError("Missing or non-finite observations")
    if df.duplicated(["recording", "agent", "frame"]).any():
        raise ValueError("Duplicate observation identifiers")
    return df.sort_values(["recording", "agent", "frame"]).reset_index(drop=True)

def load_dut(root):
    rows, sources = [], []
    for path in sorted(Path(root).glob("*_traj_*_filtered.csv")):
        d = pd.read_csv(path)
        rec, kind = path.name.split("_traj_")
        is_ped = kind.startswith("ped")
        vx = d["vx_est"] if is_ped else d.vel_est * np.cos(d.psi_est)
        vy = d["vy_est"] if is_ped else d.vel_est * np.sin(d.psi_est)
        site = rec.rsplit("_", 1)[0]  # clips at same named site are NOT independent intersections
        rows.append(pd.DataFrame(dict(site=site, recording=rec, agent=d.label.astype(str)+":"+d.id.astype(str),
            kind="pedestrian" if is_ped else "car", frame=d.frame, t=d.frame/23.98,
            x=d.x_est, y=d.y_est, vx=vx, vy=vy)))
        sources.append({"file":path.name,"sha256":digest(path),"source":DUT_BASE+path.name})
    if not rows:
        raise FileNotFoundError("No DUT filtered CSV files. Obtain them from the cited source.")
    return validate(pd.concat(rows, ignore_index=True)), sources

def load_ind(root):
    rows, sources = [], []
    for path in sorted(Path(root).rglob("*_tracks.csv")):
        prefix = path.name.removesuffix("_tracks.csv")
        meta = path.with_name(prefix+"_tracksMeta.csv")
        rec = path.with_name(prefix+"_recordingMeta.csv")
        r = pd.read_csv(rec).iloc[0]
        d = pd.read_csv(path).merge(pd.read_csv(meta)[["trackId","class"]], on="trackId", validate="many_to_one")
        rows.append(pd.DataFrame(dict(site=str(r.locationId), recording=prefix, agent=d.trackId.astype(str),
            kind=d["class"].astype(str), frame=d.frame, t=d.frame/float(r.frameRate),
            x=d.xCenter, y=d.yCenter, vx=d.xVelocity, vy=d.yVelocity)))
        for p in (path,meta,rec):
            sources.append({"file":p.name,"sha256":digest(p),"source":"https://levelxdata.com/ind-dataset/"})
    if not rows:
        raise FileNotFoundError("No inD recordings. Request access from levelXdata first.")
    return validate(pd.concat(rows, ignore_index=True)), sources
