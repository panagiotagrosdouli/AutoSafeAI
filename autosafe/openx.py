"""OpenSCENARIO XML 1.0 ingestion and explicit ASAM schema checks.
No map reconstruction or assumption that a schema-valid scenario is physically valid.
"""
from pathlib import Path
import argparse, hashlib, json
from lxml import etree
import numpy as np
import requests

SCHEMA_URL = "https://raw.githubusercontent.com/esmini/esmini/fe1e40c850e74af28ba33f01fbe374ab083c09ca/resources/schema/OpenSCENARIOv1.0.xsd"

def parser():
    return etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)

def parse(path):
    doc=etree.parse(str(path), parser())
    if doc.docinfo.doctype:
        raise ValueError("DOCTYPE is not accepted")
    return doc

def fetch_schema(path):
    path=Path(path)
    r=requests.get(SCHEMA_URL, timeout=30)
    r.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return path

def validate_xosc(path, schema_path):
    doc=parse(path)
    header=doc.find("FileHeader")
    if header is None or (header.get("revMajor"),header.get("revMinor"))!=("1","0"):
        raise ValueError("Only OpenSCENARIO XML 1.0 is supported by this validator")
    schema=etree.XMLSchema(parse(schema_path))
    ok=schema.validate(doc)
    return {"schema_valid":bool(ok),"errors":[str(e) for e in schema.error_log],
            "schema_sha256":hashlib.sha256(Path(schema_path).read_bytes()).hexdigest(),
            "xosc_sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "scope":"XML schema conformance only; no physical, legal or simulator validation"}

def extract_tracks(path):
    doc=parse(path)
    tracks=[]
    for group in doc.xpath("//ManeuverGroup"):
        refs=group.xpath("./Actors/EntityRef/@entityRef")
        if len(refs)!=1:
            continue
        for tr in group.xpath(".//Trajectory[Shape/Polyline]"):
            vertices=tr.xpath("./Shape/Polyline/Vertex")
            rows=[]
            for v in vertices:
                p=v.find("./Position/WorldPosition")
                if p is None or v.get("time") is None:
                    rows=[]
                    break
                rows.append([float(v.get("time")),float(p.get("x")),float(p.get("y"))])
            if len(rows)<3:
                continue
            a=np.asarray(rows)
            if not np.isfinite(a).all() or np.any(np.diff(a[:,0])<=0):
                raise ValueError("Nonfinite or nonmonotonic trajectory")
            tracks.append((refs[0],tr.get("name"),a))
    if not tracks:
        raise ValueError("No supported timed WorldPosition trajectories")
    return tracks

def replay_proximity(path, threshold=2.0, dt=.1):
    """Minimum center separation on common trajectory times.
    Interpolated replay of published trajectories, not a closed-loop simulation.
    Multiple trajectory actions per entity are rejected rather than conflated.
    """
    if not np.isfinite([threshold,dt]).all() or threshold<=0 or dt<=0:
        raise ValueError("Positive threshold and time step required")
    tracks=extract_tracks(path)
    if len({a for a,_,_ in tracks})!=len(tracks):
        raise ValueError("Multiple trajectories per entity need action-timing resolution")
    pairs=[]
    for i,(name,_,a) in enumerate(tracks):
        for other,_,b in tracks[i+1:]:
            start=max(a[0,0],b[0,0]); end=min(a[-1,0],b[-1,0])
            if end<=start: continue
            ts=np.unique(np.r_[np.arange(start,end,dt),end])
            pa=np.column_stack([np.interp(ts,a[:,0],a[:,j]) for j in (1,2)])
            pb=np.column_stack([np.interp(ts,b[:,0],b[:,j]) for j in (1,2)])
            distances=np.linalg.norm(pa-pb,axis=1)
            k=int(np.argmin(distances))
            pairs.append({"entity_a":name,"entity_b":other,"minimum_center_separation_m":float(distances[k]),
                          "at_trajectory_time_s":float(ts[k]),"proximity_event":bool(distances[k]<=threshold)})
    return {"source":str(path),"tracks":len(tracks),"overlapping_pairs":len(pairs),
            "threshold_m":threshold,"interpolation_step_s":dt,"pairs":pairs,
            "scope":"Trajectory-local time overlap; valid only when time references share a common clock. Not collision detection."}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("xosc",type=Path)
    p.add_argument("--schema",type=Path,required=True)
    p.add_argument("--fetch-schema",action="store_true")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--replay",action="store_true")
    args=p.parse_args()
    if args.fetch_schema: fetch_schema(args.schema)
    result=validate_xosc(args.xosc,args.schema)
    if args.replay and result["schema_valid"]: result["replay"]=replay_proximity(args.xosc)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    if not result["schema_valid"]: raise SystemExit(2)

if __name__=="__main__":
    main()
