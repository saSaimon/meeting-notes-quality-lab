"""Bounded optional real local-model experiment, independent of deterministic matrix."""
import argparse,datetime as dt,hashlib,json,time
from pathlib import Path
from urllib.request import Request,urlopen
from src.evaluator import evaluate_content
ROOT=Path(__file__).resolve().parent
PROMPT="""Extract structured meeting notes from the fictional transcript. Return only valid JSON.
Use exactly this schema:
{"summary":[{"id":"F1","claim":"verbatim decision sentence","speaker":"name","at":"MM:SS"},{"id":"F2","claim":"verbatim unresolved risk sentence","speaker":"name","at":"MM:SS"},{"id":"F3","claim":"verbatim final restriction sentence","speaker":"name","at":"MM:SS"}],"actions":[{"id":"A1","owner":"name","action":"exact action phrase without I will/by date","due":"YYYY-MM-DD","speaker":"name","at":"MM:SS"},{"id":"A2","owner":"name","action":"exact action phrase","due":"YYYY-MM-DD","speaker":"name","at":"MM:SS"}]}
Use exact source words, speaker names and timestamps; retain the original order of commitments. Do not fabricate facts or add keys. Transcript:
"""
def get_json(path,post=None):
    req=Request("http://127.0.0.1:11434"+path,data=json.dumps(post).encode() if post is not None else None,headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=75) as r:return json.loads(r.read())
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);p.add_argument("--model",choices=["qwen2.5:1.5b","qwen2.5:0.5b"],default="qwen2.5:1.5b");a=p.parse_args()
    source=ROOT/"fixtures/heldout.json";docs=json.loads(source.read_text())
    models={m["name"]:m.get("digest") for m in get_json("/api/tags")["models"]}
    if a.model not in models:raise SystemExit("Requested local model is not installed. No model download attempted.")
    rows=[]
    for doc in docs:
        prompt=PROMPT+"\n".join(f"[{x['at']}] {x['speaker']}: {x['text']}" for x in doc["utterances"])
        start=time.perf_counter()
        try:
            result=get_json("/api/generate",{"model":a.model,"prompt":prompt,"stream":False,"format":"json","options":{"temperature":0,"seed":42,"num_predict":600,"num_ctx":2048}})
            raw=result.get("response","")
            try:candidate=json.loads(raw)
            except (ValueError,TypeError):candidate=None
            checks=evaluate_content(doc,candidate)
            verdict="PASS" if all(checks.values()) else "FAIL"
            rows.append({"id":doc["id"],"prompt":prompt,"gold":doc["gold"],"raw_model_response":raw,"structured_candidate":candidate,"checks":checks,"verdict":verdict,"elapsed_ms":round((time.perf_counter()-start)*1000,3),"eval_count":result.get("eval_count"),"done_reason":result.get("done_reason")})
        except Exception as err:
            rows.append({"id":doc["id"],"prompt":prompt,"gold":doc["gold"],"verdict":"ERROR","error":type(err).__name__,"elapsed_ms":round((time.perf_counter()-start)*1000,3)})
    summary={"timestamp_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"model":a.model,"digest":models[a.model],
             "dataset_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"scheduled":len(docs),"actual_model_responses":sum("raw_model_response" in r for r in rows),
             "passed":sum(r["verdict"]=="PASS" for r in rows),"failed":sum(r["verdict"]=="FAIL" for r in rows),"errors":sum(r["verdict"]=="ERROR" for r in rows),
             "scope":"Three separate fictional transcripts with pre-authored gold, exact structured extraction rubric, no repetitions. Not a benchmark or a general semantic judgement.",
             "release_gate":"HUMAN_REVIEW_REQUIRED" if all(r["verdict"]=="PASS" for r in rows) else "BLOCKED"}
    a.output.mkdir(parents=True,exist_ok=True);(a.output/"report.json").write_text(json.dumps({"summary":summary,"cases":rows},indent=2)+"\n")
    print(json.dumps(summary,indent=2));return int(summary["release_gate"]=="BLOCKED")
if __name__=="__main__":raise SystemExit(main())
