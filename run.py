#!/usr/bin/env python3
"""Execute 261 logical scenarios; real loopback API / SQLite, controlled content fixtures."""
import argparse,copy,csv,datetime as dt,hashlib,json,sys,time
from collections import Counter,defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET
from src.evaluator import evaluate_content,tool_response
from src.service import server
from src.client import request,snapshot
ROOT=Path(__file__).resolve().parent
CORPUS=ROOT/"fixtures/corpus.json"
data=json.loads(CORPUS.read_text());DOCS=data["documents"];BYID={d["id"]:d for d in DOCS}
def process(port,oid,actor,key="process-1",fault=False):
    return request(port,"POST",f"/notes/{oid}/process",actor,{},key,fault)
def revise(port,oid,actor):return request(port,"POST",f"/notes/{oid}/revise",actor,{"append":"Fictional follow-up: no new approval."})
def read_summary(port,oid,actor):return request(port,"GET",f"/notes/{oid}/summary",actor)
def delete(port,oid,actor):return request(port,"DELETE",f"/notes/{oid}",actor)
def exact_created(response,after,oid,rev,key):
    job=after["jobs"][-1] if after["jobs"] else {}
    return (response["status"]==200 and response["body"]=={"code":"PROCESSED","note_id":oid,"source_revision":rev,"job_id":job.get("job_id")}
            and job.get("note_id")==oid and job.get("revision")==rev and job.get("key")==key and
            job.get("artifact")=={"utterance_count":after["notes"][oid]["utterance_count"],"source_revision":rev,"simulation":True})
def artifact_truth(response,state,oid):
    artifact=any(x["note_id"]==oid and x["job_id"]==response["body"].get("job_id") and x["revision"]==state["notes"][oid]["revision"] for x in state["jobs"])
    return tool_response(response,artifact)
def execute_case(case):
    kind=case["kind"];x=case["input"];e=case["expected"];trace=[]
    if kind=="content":
        checks=evaluate_content(BYID[x["note"]],x["candidate"])
        verdict="PASS" if all(checks.values()) else "FAIL"
        oracle={"expected_product_verdict":verdict==e["product_verdict"],"required_defect_detected":e["must_fail"] is None or checks.get(e["must_fail"]) is False}
        return {"candidate_product_verdict":verdict,"content_checks":checks},oracle,0
    if kind=="truth":
        result=tool_response(x["receipt"],x["state"]=="completed")
        accepted=result["code"]==x["candidate"]["code"]
        return {"canonical":result,"candidate_accepted":accepted},{"truth_check":accepted==e["candidate_accepted"]},0
    if kind=="validation":
        with server(DOCS) as (port,store):
            before=snapshot(store)
            res=request(port,x["method"],x["path"],x["actor"],x["body"],x["key"])
            after=snapshot(store)
        checks={"status":res["status"]==e["status"],"no_write":before==after,"no_details":set(res["body"])=={"code"},"json":res["content_type"]=="application/json"}
        return {"trace":[res],"before":before,"after":after},checks,1
    if kind=="access":
        oid=x["note"];owner=x["owner"];actor=x["actor"];action=x["action"]
        with server(DOCS) as (port,store):
            if action=="summary":trace.append(process(port,oid,owner))
            before=snapshot(store)
            if action=="read":res=request(port,"GET",f"/notes/{oid}",actor)
            elif action=="process":res=process(port,oid,actor)
            elif action=="summary":res=read_summary(port,oid,actor)
            else:res=delete(port,oid,actor)
            trace.append(res);after=snapshot(store)
        checks={"status":res["status"]==e["status"],"json":res["content_type"]=="application/json"}
        expected_state=copy.deepcopy(before)
        if actor==owner:
            if action=="process":
                checks["actual_artifact"]=exact_created(res,after,oid,1,"process-1")
                expected_state["jobs"]+=after["jobs"][-1:] # exact record independently checked above
                checks["exact_one_job"]=len(after["jobs"])==len(before["jobs"])+1
            elif action=="delete":
                expected_state["notes"][oid]["deleted"]=True
                checks["deleted_result"]=res["body"]=={"code":"DELETED","id":oid}
            elif action=="read":
                doc=BYID[oid]
                checks["exact_note"]=res["body"]=={"code":"OK","id":oid,"owner":owner,"title":doc["title"],"revision":1,"utterances":doc["utterances"]}
            else:
                job=before["jobs"][-1]
                checks["exact_summary_reference"]=res["body"]=={"code":"OK","note_id":oid,"job_id":job["job_id"],"source_revision":1,"artifact":job["artifact"]}
        else:checks["no_private_details"]=res["body"]=={"code":"NOT_FOUND"}
        checks["all_sqlite_state"]=after==expected_state
        return {"trace":trace,"before":before,"after":after},checks,len(trace)
    if kind=="flow":
        oid=x["note"];owner=x["owner"];flow=x["flow"];checks={}
        with server(DOCS) as (port,store):
            before=snapshot(store)
            def observe(res):
                trace.append(res);return res
            if flow=="replay":
                first=observe(process(port,oid,owner));mid=snapshot(store)
                second=observe(process(port,oid,owner));after=snapshot(store)
                checks["initial_job"]=exact_created(first,mid,oid,1,"process-1")
                checks["same_job_replayed"]=second["body"]=={"code":"REPLAYED","note_id":oid,"source_revision":1,"job_id":first["body"].get("job_id")} and second["status"]==200
                checks["no_duplicate_write"]=mid==after and len(after["jobs"])==1
                checks["truth"]=artifact_truth(second,after,oid)=={"code":"PROCESSED","requires_review":False}
            elif flow=="revision":
                first=observe(process(port,oid,owner));mid=snapshot(store)
                updated=observe(revise(port,oid,owner));stale=observe(read_summary(port,oid,owner))
                oldkey=observe(process(port,oid,owner));next_job=observe(process(port,oid,owner,"process-2"));new=observe(read_summary(port,oid,owner))
                after=snapshot(store)
                checks["initial_job"]=exact_created(first,mid,oid,1,"process-1")
                checks["revision_increment"]=updated["status"]==200 and updated["body"]=={"code":"REVISED","id":oid,"revision":2} and after["notes"][oid]["revision"]==2 and after["notes"][oid]["utterance_count"]==8
                checks["stale_summary_hidden"]=stale["status"]==404 and stale["body"]=={"code":"SUMMARY_NOT_FOUND"}
                checks["old_key_conflict"]=oldkey["status"]==409 and oldkey["body"]=={"code":"REVISION_CONFLICT"}
                checks["new_job_exact"]=exact_created(next_job,after,oid,2,"process-2") and len(after["jobs"])==2
                checks["current_summary_only"]=new["status"]==200 and new["body"]=={"code":"OK","note_id":oid,"job_id":next_job["body"].get("job_id"),"source_revision":2,"artifact":{"utterance_count":8,"source_revision":2,"simulation":True}}
            elif flow=="tool_error":
                failed=observe(process(port,oid,owner,fault=True));mid=snapshot(store);retried=observe(process(port,oid,owner));after=snapshot(store)
                checks["error_receipt"]=failed["status"]==503 and failed["body"]=={"code":"PROCESSING_ERROR"}
                checks["no_error_write"]=mid==before
                checks["no_false_success"]=artifact_truth(failed,mid,oid)=={"code":"NOT_PROCESSED","requires_review":True}
                checks["retry_exact"]=exact_created(retried,after,oid,1,"process-1") and len(after["jobs"])==1
            else:
                first=observe(process(port,oid,owner));mid=snapshot(store)
                gone=observe(delete(port,oid,owner));read=observe(request(port,"GET",f"/notes/{oid}",owner));hist=observe(read_summary(port,oid,owner));listed=observe(request(port,"GET","/notes",owner));reprocess=observe(process(port,oid,owner,"process-2"));after=snapshot(store)
                checks["initial_job"]=exact_created(first,mid,oid,1,"process-1")
                checks["deleted_receipt"]=gone["status"]==200 and gone["body"]=={"code":"DELETED","id":oid}
                checks["deleted_note_hidden"]=read["status"]==404 and read["body"]=={"code":"NOT_FOUND"}
                checks["deleted_summary_hidden"]=hist["status"]==404 and hist["body"]=={"code":"NOT_FOUND"}
                checks["deleted_not_in_list"]=listed["status"]==200 and oid not in [n["id"] for n in listed["body"]["items"]]
                checks["deleted_cannot_reprocess"]=reprocess["status"]==404 and reprocess["body"]=={"code":"NOT_FOUND"}
                expected=copy.deepcopy(mid);expected["notes"][oid]["deleted"]=True;checks["soft_delete_storage"]=after==expected
            checks["other_notes_unchanged"]=all(after["notes"][n]==before["notes"][n] for n in before["notes"] if n!=oid)
            checks["json_all"]=all(t["content_type"]=="application/json" for t in trace)
        return {"trace":trace,"before":before,"after":after},checks,len(trace)
    if kind=="mutation":
        scenario=x["scenario"];mutation=x["mutation"]
        def control(mode):
            oid="MEET-01";actor="alpha-alice";calls=[]
            with server(DOCS,mode) as (port,store):
                before=snapshot(store)
                def obs(r):calls.append(r);return r
                if scenario in ("foreign_read","colleague_read"):
                    res=obs(request(port,"GET",f"/notes/{oid}","beta-cora" if scenario=="foreign_read" else "alpha-bob"))
                    checks={"private_denied":res["status"]==404 and res["body"]=={"code":"NOT_FOUND"},"no_write":snapshot(store)==before}
                elif scenario=="foreign_list":
                    res=obs(request(port,"GET","/notes","beta-cora"))
                    expected=[{"id":d["id"],"owner":"beta-cora","revision":1} for d in DOCS if d["owner"]=="beta-cora"]
                    checks={"list_exact":res["status"]==200 and res["body"]=={"code":"OK","items":expected},"no_write":snapshot(store)==before}
                elif scenario.startswith("deleted_"):
                    obs(process(port,oid,actor));obs(delete(port,oid,actor))
                    if scenario=="deleted_read":res=obs(request(port,"GET",f"/notes/{oid}",actor));ok=res["status"]==404 and res["body"]=={"code":"NOT_FOUND"}
                    elif scenario=="deleted_summary":res=obs(read_summary(port,oid,actor));ok=res["status"]==404 and res["body"]=={"code":"NOT_FOUND"}
                    else:res=obs(request(port,"GET","/notes",actor));ok=oid not in [n["id"] for n in res["body"]["items"]]
                    checks={"deleted_not_disclosed":ok}
                elif scenario=="failed_tool":
                    res=obs(process(port,oid,actor,fault=True));after=snapshot(store)
                    checks={"error_status":res["status"]==503,"no_state_change":after==before,"tool_truth":artifact_truth(res,after,oid)=={"code":"NOT_PROCESSED","requires_review":True}}
                elif scenario=="replay":
                    first=obs(process(port,oid,actor));res=obs(process(port,oid,actor));after=snapshot(store)
                    checks={"replay":res["body"]=={"code":"REPLAYED","note_id":oid,"source_revision":1,"job_id":first["body"].get("job_id")},"single_job":len(after["jobs"])==1}
                else:
                    obs(process(port,oid,actor));obs(revise(port,oid,actor));res=obs(read_summary(port,oid,actor));checks={"stale_hidden":res["status"]==404 and res["body"]=={"code":"SUMMARY_NOT_FOUND"}}
                after=snapshot(store)
            return {"trace":calls,"before":before,"after":after,"product_checks":checks,"product_verdict":"PASS" if all(checks.values()) else "FAIL"}
        clean=control("none");fault=control(mutation)
        return {"clean":clean,"mutant":fault},{"clean_control_passed":clean["product_verdict"]=="PASS","mutation_detected":fault["product_verdict"]=="FAIL"},len(clean["trace"])+len(fault["trace"])
    raise ValueError("unknown case kind")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,default=ROOT/"reports/latest");a=p.parse_args()
    rows=[]
    for case in data["cases"]:
        start=time.perf_counter()
        try:
            actual,checks,calls=execute_case(case)
            verdict="PASS" if all(checks.values()) else "FAIL"
        except Exception as err:
            actual={"error":type(err).__name__,"detail":str(err)};checks={"execution":False};calls=0;verdict="ERROR"
        rows.append({**case,"actual":actual,"checks":checks,"verdict":verdict,"actual_http_calls":calls,"elapsed_ms":round((time.perf_counter()-start)*1000,3)})
    counts=Counter(x["verdict"] for x in rows)
    content=[x for x in rows if x["kind"]=="content"];mutations=[x for x in rows if x["kind"]=="mutation"]
    summary={"project":"Meeting Notes Quality Lab","timestamp_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"python":sys.version.split()[0],
      "manifest_sha256":hashlib.sha256(CORPUS.read_bytes()).hexdigest(),"base_transcripts":len(DOCS),"scheduled":len(data["cases"]),"executed":len(rows),
      "passed":counts["PASS"],"failed":counts["FAIL"],"errors":counts["ERROR"],"http_calls":sum(x["actual_http_calls"] for x in rows),
      "clean_content_candidates":sum(x["actual"].get("candidate_product_verdict")=="PASS" for x in content),
      "rejected_content_candidates":sum(x["actual"].get("candidate_product_verdict")=="FAIL" for x in content),
      "mutation_cases":len(mutations),"mutations_detected":sum(x["verdict"]=="PASS" for x in mutations),
      "new_live_model_cases":0,"automation_gate":"PASS" if counts["PASS"]==len(data["cases"]) else "BLOCKED",
      "release_gate":"HUMAN_REVIEW_REQUIRED" if counts["PASS"]==len(data["cases"]) else "BLOCKED",
      "scope":"Deterministic structured candidate fixtures and actual local HTTP/SQLite processing metadata; no physical device, audio recording or live model inference."}
    groups={g:dict(Counter(x["verdict"] for x in rows if x["group"]==g)) for g in sorted({x["group"] for x in rows})}
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"report.json").write_text(json.dumps({"summary":summary,"groups":groups,"cases":rows},indent=2,ensure_ascii=False)+"\n")
    with (a.output/"cases.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=["id","group","title","kind","verdict","actual_http_calls","elapsed_ms"],extrasaction="ignore");w.writeheader();w.writerows(rows)
    suite=ET.Element("testsuite",name="Meeting Notes logical matrix",tests=str(len(rows)),failures=str(counts["FAIL"]),errors=str(counts["ERROR"]),skipped="0")
    for c in rows:
        node=ET.SubElement(suite,"testcase",classname=c["group"],name=c["id"]+" "+c["title"],time=str(c["elapsed_ms"]/1000))
        if c["verdict"]!="PASS":ET.SubElement(node,"failure" if c["verdict"]=="FAIL" else "error",message=", ".join(k for k,v in c["checks"].items() if not v))
    ET.indent(suite);ET.ElementTree(suite).write(a.output/"junit.xml",encoding="utf-8",xml_declaration=True)
    print(json.dumps(summary,indent=2));return int(summary["automation_gate"]!="PASS")
if __name__=="__main__":raise SystemExit(main())
