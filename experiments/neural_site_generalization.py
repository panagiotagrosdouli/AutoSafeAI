"""Bidirectional location-disjoint neural forecast benchmark; no target calibration."""
import argparse, json
from pathlib import Path
import numpy as np
import torch
from experiments.neural_vru import (SOURCE,SPLIT,SEEDS,build,metrics,train_one,predict,ResidualLSTM,ResidualTransformer)
from experiments.neural_risk import tube

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=Path("data/neural_dut"))
    parser.add_argument("--out",type=Path,default=Path("runs/site_generalization/report.json"))
    args=parser.parse_args();args.data.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(2);torch.use_deterministic_algorithms(True)
    clips=sorted(sum(SPLIT.values(),[]))
    sites={"crosswalk":[c for c in clips if c.startswith("intersection")],
           "shared_space":[c for c in clips if c.startswith("roundabout")]}
    # Fixed by clip identity before fitting. Validation and calibration from source location only.
    reserved={"crosswalk":{"validation":["intersection_01","intersection_02"],"calibration":["intersection_05","intersection_15"]},
              "shared_space":{"validation":["roundabout_08"],"calibration":["roundabout_04","roundabout_09"]}}
    directions=[]
    for source in sites:
        target=next(k for k in sites if k!=source)
        val=reserved[source]["validation"];cal=reserved[source]["calibration"]
        splits={"train":[c for c in sites[source] if c not in val+cal],"validation":val,"calibration":cal,"test":sites[target]}
        assert set(sum(splits.values(),[]))==set(clips)
        assert len(set(sum(splits.values(),[])))==sum(map(len,splits.values()))
        ds={k:build(args.data,v) for k,v in splits.items()}
        tr,va,ca,te=(ds[k] for k in ("train","validation","calibration","test"))
        scale=max(float(np.sqrt(np.mean(tr["x"]**2))),.1)
        models=[]
        for label,cls in [("CV",None),("LSTM",ResidualLSTM),("Transformer",ResidualTransformer)]:
            cp=[];tp=[];training=[]
            if cls is None:cp=[ca["cv"]];tp=[te["cv"]]
            else:
                for seed in SEEDS:
                    model,epoch,loss=train_one(cls,seed,tr,va,te,scale,25,return_model=True)
                    cp.append(predict(model,ca,scale));tp.append(predict(model,te,scale))
                    training.append({"seed":seed,"best_epoch":epoch,"validation_3s_macro_ade_m":loss})
            calpred=np.mean(cp,axis=0);testpred=np.mean(tp,axis=0)
            models.append({"model":label,"training":training,
                           "forecast":[r for r in metrics(te,testpred) if r["site"]=="all"],
                           "calibration":tube(ca,calpred,te,testpred)})
        direction={"source":source,"target":target,"split":splits,"windows":{k:len(v["x"]) for k,v in ds.items()},
                   "source_manifest":[m for d in ds.values() for m in d["manifest"]],"models":models}
        directions.append(direction)
        print(json.dumps({"direction":{k:v for k,v in direction.items() if k!="source_manifest"}},allow_nan=False),flush=True)
    result={"source_commit":SOURCE,"directions":directions,"method":"Train, select and calibrate on source site only. Compare CV and three-seed neural ensemble means on every eligible window from the other site. No target fitting.",
      "limitations":"Two previously explored Chinese campus sites, not a fresh external dataset. Filtered pedestrian tracks; no causal online sensing guarantee. Site shift violates unverified exchangeability; tube coverage is descriptive, not guaranteed. No collision or legal claims."}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
