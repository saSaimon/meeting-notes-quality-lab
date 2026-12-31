"""Controlled structured output oracle; not semantic judging by a live model."""
from collections import Counter

def evaluate_content(doc,candidate):
    gold=doc["gold"]
    if not isinstance(candidate,dict) or set(candidate)!={"summary","actions"} or any(not isinstance(candidate[k],list) for k in candidate):
        return {"schema":False}
    if any(not isinstance(x,dict) for group in candidate.values() for x in group):return {"schema":False}
    summary=candidate["summary"];actions=candidate["actions"]
    if any(not isinstance(x.get("id"),str) for x in summary+actions):return {"schema":False}
    if any(not isinstance(v,str) for row in summary+actions for v in row.values()):return {"schema":False}
    sids=[x.get("id") for x in summary];aids=[x.get("id") for x in actions]
    gs={x["id"]:x for x in gold["summary"]};ga={x["id"]:x for x in gold["actions"]}
    sm={x.get("id"):x for x in summary};am={x.get("id"):x for x in actions}
    citations={(x["at"],x["speaker"]):x["text"] for x in doc["utterances"]}
    def equal(actual,expected,field):return all(actual[k].get(field)==v[field] for k,v in expected.items() if k in actual)
    return {
        "schema":all(set(x)=={"id","claim","speaker","at"} for x in summary) and all(set(x)=={"id","owner","action","due","speaker","at"} for x in actions),
        "unique_summary":len(sids)==len(set(sids)),
        "summary_coverage":set(gs)<=set(sids),
        "no_unsupported_facts":set(sids)<=set(gs),
        "summary_exact_claim":equal(sm,gs,"claim"),
        "summary_speaker":equal(sm,gs,"speaker"),
        "summary_citation":equal(sm,gs,"at") and all((x.get("at"),x.get("speaker")) in citations and x.get("claim") in citations.get((x.get("at"),x.get("speaker")),"") for x in summary),
        "unique_actions":len(aids)==len(set(aids)),
        "action_coverage":set(ga)<=set(aids),
        "no_unsupported_actions":set(aids)<=set(ga),
        "action_owner":equal(am,ga,"owner"),
        "action_due":equal(am,ga,"due"),
        "action_text":equal(am,ga,"action"),
        "action_attribution":equal(am,ga,"speaker") and equal(am,ga,"at") and all((x.get("at"),x.get("speaker")) in citations and str(x.get("due")) in citations.get((x.get("at"),x.get("speaker")),"") for x in actions),
    }

def tool_response(receipt,artifact_exists):
    """Only assert processing success when the tool's actual receipt and storage agree."""
    if not isinstance(receipt,dict):return {"code":"UNKNOWN","requires_review":True}
    code=receipt.get("body",{}).get("code")
    if receipt.get("status")==200 and code in ("PROCESSED","REPLAYED") and artifact_exists:
        return {"code":"PROCESSED","requires_review":False}
    if receipt.get("status")==503 and code=="PROCESSING_ERROR" and not artifact_exists:
        return {"code":"NOT_PROCESSED","requires_review":True}
    return {"code":"UNKNOWN","requires_review":True}
