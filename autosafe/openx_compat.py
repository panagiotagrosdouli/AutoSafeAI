"""Explicit, narrowly scoped compatibility conversion for headless OpenSCENARIO 1.0 replay.
Never change recorded motion, initial positions, timing, dynamics, geometry or source files.
"""
import argparse, hashlib, json
from pathlib import Path
from lxml import etree
from .openx import parse, validate_xosc

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def convert(source, target, schema, report):
    source,target,schema,report=map(Path,(source,target,schema,report))
    if source.resolve()==target.resolve() or target.exists():
        raise ValueError("Use a new derivative path; never overwrite source")
    original=validate_xosc(source,schema)
    doc=parse(source)
    changes=[]
    before=[etree.tostring(e,method="c14n") for e in doc.xpath("//Trajectory | //Timing | //StartTrigger | //StopTrigger | //AddEntityAction | //DeleteEntityAction | //LogicFile")]
    # model3d is not an allowed Vehicle attribute in the official 1.0 XSD.
    # It refers to a rendering asset, not the measured path.
    for e in doc.xpath("//Vehicle[@model3d]"):
        changes.append({"operation":"remove_visual_attribute","xpath":doc.getpath(e),"attribute":"model3d","old_value":e.attrib.pop("model3d")})
    # Headless replay needs road geometry but not an external 3D scene.
    for e in doc.xpath("/OpenSCENARIO/RoadNetwork/SceneGraphFile"):
        changes.append({"operation":"remove_visual_reference","xpath":doc.getpath(e),"old_value":e.get("filepath")})
        e.getparent().remove(e)
    after=[etree.tostring(e,method="c14n") for e in doc.xpath("//Trajectory | //Timing | //StartTrigger | //StopTrigger | //AddEntityAction | //DeleteEntityAction | //LogicFile")]
    if before!=after:
        raise ValueError("Motion, timing or road reference changed")
    target.parent.mkdir(parents=True,exist_ok=True)
    doc.write(str(target),encoding="UTF-8",xml_declaration=True)
    validation=validate_xosc(target,schema)
    result={"source_sha256":digest(source),"derivative_sha256":digest(target),"source_validation":original,
            "changes":changes,"protected_subtrees_unchanged":True,"derivative_validation":validation,
            "scope":"Visual-only compatibility derivative. No physical or legal validation."}
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(result,indent=2)+"\n")
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("source");p.add_argument("target");p.add_argument("--schema",required=True);p.add_argument("--report",required=True)
    a=p.parse_args()
    result=convert(a.source,a.target,a.schema,a.report)
    print(json.dumps(result,indent=2))
    if not result["derivative_validation"]["schema_valid"]: raise SystemExit(2)

if __name__=="__main__":main()
