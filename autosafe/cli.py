import argparse,json
from pathlib import Path
from .data import load_dut,load_ind,fetch_dut
from .analysis import describe,transfer_speed,vru_baseline
from .simulation import pairs,monte_carlo
from .llm import formalize,generate

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dataset",choices=["dut","ind"],required=True)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--download-dut",action="store_true",help="Only after checking source dataset permissions")
    p.add_argument("--holdout",help="Recording ID for independent simulation validation")
    p.add_argument("--runs",type=int,default=1000)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--source-site")
    p.add_argument("--target-site")
    p.add_argument("--transfer-speed",type=float)
    p.add_argument("--transfer-class",default="car")
    p.add_argument("--llm-model",help="Installed Ollama model; optional")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.download_dut:
        if a.dataset!="dut": p.error("Only DUT can be downloaded here")
        fetch_dut(a.data)
    d,manifest=(load_dut if a.dataset=="dut" else load_ind)(a.data)
    report={"dataset":a.dataset,"sources":manifest,"observed_statistics":describe(d),
        "vru_baseline":vru_baseline(d),"scope":"experimental; no road safety certification"}
    if any(x is not None for x in (a.source_site,a.target_site,a.transfer_speed)):
        if any(x is None for x in (a.source_site,a.target_site,a.transfer_speed)): p.error("Provide all transfer arguments")
        report["transfer"]=transfer_speed(d,a.source_site,a.target_site,a.transfer_class,a.transfer_speed)
    if a.holdout or a.llm_model:
        interactions=pairs(d)
    if a.holdout:
        test=interactions[interactions.recording==a.holdout]
        train=interactions[interactions.recording!=a.holdout]
        report["monte_carlo"]=monte_carlo(train,test,a.runs,a.seed)
    if a.llm_model:
        if a.dataset!="ind": p.error("German StVO rules are only used with German inD data")
        rule=formalize(a.llm_model,"DE","Fußgängerüberwege Überqueren Fahrbahn ermöglichen")
        report["rule_proposal"]=rule
        report["scenario_proposal"]=generate(a.llm_model,rule,interactions)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print(f"Wrote {a.out}")

if __name__=="__main__":
    main()
