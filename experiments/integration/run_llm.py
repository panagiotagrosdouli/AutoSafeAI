"""Execute the local LLM against live official law. No fallback results."""
import json
import argparse
from pathlib import Path
from autosafe.llm import retrieve, formalize, ollama_json
from hashlib import sha256
import requests

out=Path("runs/llm")
out.mkdir(parents=True,exist_ok=True)
model="qwen2.5:3b"
query="Fußgängerüberwege Überqueren Fahrbahn ermöglichen"
parser=argparse.ArgumentParser()
parser.add_argument("--snapshot-on-network-error",action="store_true")
args=parser.parse_args()
mode="live"
try:
    docs=retrieve(query,"DE")
except (requests.ConnectionError, requests.Timeout) as exc:
    if not args.snapshot_on_network_error:
        raise
    docs=[json.loads(Path("rules/de_stvo_26.snapshot.json").read_text())]
    mode="dated_excerpt_snapshot"
    (out/"network_failure.json").write_text(json.dumps({"error":str(exc),"mode":mode},indent=2))
(out/"retrieval.json").write_text(json.dumps([{"id":d["id"],"url":d["url"],"mode":mode,"text_sha256":sha256(d["text"].encode()).hexdigest()} for d in docs],indent=2))
tags=requests.get("http://127.0.0.1:11434/api/tags",timeout=10)
tags.raise_for_status()
(out/"model_manifest.json").write_text(tags.text)
try:
    rule=formalize(model,"DE",query,documents=docs,trace=lambda raw:(out/"rule_raw.txt").write_text(raw))
    (out/"rule.json").write_text(json.dumps(rule,ensure_ascii=False,indent=2))
    report=json.loads(Path("reports/dut_llm_crossing_001.json").read_text())
    variants=[{"index":i,"label":r["label"],"speed_mps":r["vehicle_speed_mps"]} for i,r in enumerate(report["results"])]
    result=ollama_json(model,"Choose a candidate index for a virtual crossing test. Return candidate_index and rationale. Do not claim legal compliance or invent speeds.",{"rule":rule,"variants":variants,"jurisdiction_warning":"DUT source in China; German rule is not applied to source observations."},schema={"type":"object","properties":{"candidate_index":{"type":"integer","enum":list(range(len(variants)))},"rationale":{"type":"string"}},"required":["candidate_index","rationale"],"additionalProperties":False},trace=lambda raw:(out/"scenario_raw.txt").write_text(raw))
    i=result.get("candidate_index")
    if type(i) is not int or not 0<=i<len(variants):
        raise ValueError("Invalid candidate index")
    (out/"scenario.json").write_text(json.dumps({"model_output":result,"selected":variants[i],"status":"proposal only, no map or compliance verification"},ensure_ascii=False,indent=2))
except Exception as exc:
    (out/"failure.json").write_text(json.dumps({"error":str(exc),"status":"failed; no substituted output"},indent=2))
    raise
