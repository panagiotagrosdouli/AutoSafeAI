"""Run a real local esmini executable; never manufacture simulation output."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from .openx import validate_xosc

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def run(executable, scenario, schema, output, timeout=120):
    executable, scenario, schema, output = (Path(p).resolve() for p in (executable,scenario,schema,output))
    if not executable.is_file():
        raise FileNotFoundError("Install esmini and supply its executable")
    output.mkdir(parents=True, exist_ok=True)
    csv=output/"esmini.csv"
    log=output/"esmini.log"
    report=output/"report.json"
    if any(p.exists() for p in (csv,log,report)):
        raise FileExistsError("Use a new output directory to avoid stale results")
    validation=validate_xosc(scenario,schema)
    result={"validation":validation,"engine_sha256":sha(executable),"scenario_sha256":sha(scenario),
            "status":"schema_invalid","scope":"Trajectory replay; not closed-loop AV validation"}
    if validation["schema_valid"]:
        command=[str(executable),"--headless","--fixed_timestep","0.05","--osc",str(scenario),"--csv_logger",str(csv)]
        result["command"]=command
        try:
            with log.open("wb") as stream:
                proc=subprocess.run(command,cwd=scenario.parent,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout,check=False)
            result["returncode"]=proc.returncode
            result["status"]="executed" if proc.returncode==0 and csv.is_file() and csv.stat().st_size>0 else "engine_failed_or_no_csv"
            if csv.is_file():
                result["csv_sha256"]=sha(csv)
                result["csv_bytes"]=csv.stat().st_size
        except subprocess.TimeoutExpired:
            result["status"]="timeout"
        result["log_sha256"]=sha(log)
    report.write_text(json.dumps(result,indent=2)+"\n")
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--engine",required=True)
    p.add_argument("--scenario",required=True)
    p.add_argument("--schema",required=True)
    p.add_argument("--out",required=True)
    args=p.parse_args()
    result=run(args.engine,args.scenario,args.schema,args.out)
    if result["status"]!="executed":
        raise SystemExit(2)
if __name__=="__main__":
    main()
